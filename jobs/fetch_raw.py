"""Fetch timestamped raw bootstrap and fixture snapshots from the FPL API."""

import argparse
import gzip
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import requests


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
LOG_DIR = PROJECT_ROOT / "logs"
LOCK_PATH = LOG_DIR / "fetch_raw.lock"
API_BASE = "https://fantasy.premierleague.com/api"
USER_AGENT = "FantasyLab-raw-data-collector/1.0 (academic project)"
REQUEST_TIMEOUT = 30
MAX_ATTEMPTS = 4
BACKOFF_SECONDS = 1.0
SNAPSHOT_ENDPOINTS = {
    "bootstrap-static": "bootstrap-static/",
    "fixtures": "fixtures/",
}

logger = logging.getLogger("fantasylab.fetch_raw")


def configure_logging() -> None:
    """Write rotating logs to the repository's logs directory and to the console."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = RotatingFileHandler(
        LOG_DIR / "fetch_raw.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


class RunLock:
    """Hold an OS-level, non-blocking lock so the same job cannot overlap itself."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.file = None

    def __enter__(self) -> "RunLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = self.path.open("a+b")
        self.file.seek(0, os.SEEK_END)
        if self.file.tell() == 0:
            self.file.write(b"\0")
            self.file.flush()
        self.file.seek(0)

        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError) as exc:
            self.file.close()
            self.file = None
            raise RuntimeError("Another fetch_raw.py run is already active") from exc
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        if self.file is None:
            return
        self.file.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(self.file.fileno(), fcntl.LOCK_UN)
        self.file.close()


def utc_timestamp(now: datetime | None = None) -> str:
    """Return a filesystem-safe UTC timestamp with microseconds to avoid collisions."""
    value = now if now is not None else datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def fetch_json(
    session: requests.Session,
    url: str,
    attempts: int = MAX_ATTEMPTS,
    backoff_seconds: float = BACKOFF_SECONDS,
) -> Any:
    """GET and decode JSON, retrying transient failures with exponential backoff."""
    last_error: requests.RequestException | None = None
    for attempt in range(attempts):
        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            last_error = exc
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code is not None and 400 <= status_code < 500 and status_code != 429:
                raise
            if attempt + 1 < attempts:
                delay = backoff_seconds * (2**attempt)
                logger.warning(
                    "Request failed (attempt %d/%d); retrying in %.1f seconds: %s",
                    attempt + 1,
                    attempts,
                    delay,
                    url,
                )
                time.sleep(delay)

    raise RuntimeError(f"Request failed after {attempts} attempts: {url}") from last_error


def save_snapshot(name: str, data: Any) -> Path:
    """Create a new timestamped JSON file without replacing an earlier snapshot."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / f"{name}_{utc_timestamp()}.json"
    with target.open("x", encoding="utf-8") as snapshot:
        json.dump(data, snapshot, ensure_ascii=False, indent=2)
        snapshot.write("\n")
    logger.info("Saved snapshot: %s", target)
    return target


def cleanup_old_snapshots(days: int, action: str) -> int:
    """Compress or delete JSON snapshots older than the requested number of days."""
    if days <= 0:
        raise ValueError("Cleanup days must be greater than zero")
    if not RAW_DIR.exists():
        logger.info("Raw data directory does not exist; nothing to clean")
        return 0

    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).timestamp()
    failures = 0
    for source in RAW_DIR.rglob("*"):
        if not source.is_file() or source.name.endswith(".lock"):
            continue
        if not (source.name.endswith(".json") or source.name.endswith(".json.gz")):
            continue
        try:
            source_stat = source.stat()
            if source_stat.st_mtime >= cutoff:
                continue
            if action == "delete":
                source.unlink()
                logger.info("Deleted old snapshot: %s", source)
            elif source.suffix == ".json":
                target = source.with_suffix(source.suffix + ".gz")
                with source.open("rb") as input_file, gzip.open(target, "xb") as output_file:
                    shutil.copyfileobj(input_file, output_file)
                os.utime(target, (source_stat.st_atime, source_stat.st_mtime))
                source.unlink()
                logger.info("Compressed old snapshot: %s", target)
        except OSError:
            failures += 1
            logger.exception("Could not clean snapshot: %s", source)
    return failures


def collect_snapshots() -> int:
    """Fetch bootstrap and fixtures; return non-zero if either snapshot fails."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    failures = 0
    for name, endpoint in SNAPSHOT_ENDPOINTS.items():
        try:
            data = fetch_json(session, f"{API_BASE}/{endpoint}")
            save_snapshot(name, data)
        except (requests.RequestException, RuntimeError, OSError, ValueError):
            failures += 1
            logger.exception("Failed to collect %s", name)
    session.close()
    return 1 if failures else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cleanup-days",
        type=int,
        help="clean snapshots older than this many days, then exit",
    )
    parser.add_argument(
        "--cleanup-action",
        choices=("compress", "delete"),
        default="compress",
        help="cleanup action when --cleanup-days is supplied (default: compress)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    configure_logging()

    if args.cleanup_days is not None:
        try:
            with RunLock(LOCK_PATH):
                return 1 if cleanup_old_snapshots(args.cleanup_days, args.cleanup_action) else 0
        except (RuntimeError, ValueError):
            logger.exception("Snapshot cleanup could not be completed")
            return 1

    try:
        with RunLock(LOCK_PATH):
            return collect_snapshots()
    except RuntimeError:
        logger.exception("Raw-data collection could not start")
        return 1


if __name__ == "__main__":
    sys.exit(main())
