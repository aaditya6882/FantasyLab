"""Fetch timestamped raw bootstrap and fixture snapshots from the FPL API."""

import json
import logging
import os
from pathlib import Path
import sys
import time
from datetime import date, datetime, timezone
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
    """Log to the repository's logs directory and to the console."""
    import logging.handlers

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if logger.handlers:
        return
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / "fetch_raw.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.setLevel(logging.INFO)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


class RunLock:
    """Hold an OS-level, non-blocking lock so this job cannot overlap itself."""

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


def utc_date(now: datetime | None = None) -> date:
    """Return the UTC calendar date used to group one day's raw snapshot."""
    value = now if now is not None else datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).date()


def utc_timestamp(now: datetime | None = None) -> str:
    """Return a filesystem-safe UTC timestamp with microseconds."""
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
    if attempts < 1:
        raise ValueError("attempts must be at least one")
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
    """Save bootstrap or fixtures in the UTC-dated raw-data directory."""
    if name not in SNAPSHOT_ENDPOINTS:
        raise ValueError(f"Unsupported snapshot name: {name}")
    snapshot_dir = RAW_DIR / utc_date().isoformat()
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    target = snapshot_dir / f"{name}.json"
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    logger.info("Saved snapshot: %s", target)
    return target


def save_event_live(event_id: int, data: Any) -> Path:
    """Save one gameweek's event-live JSON into today's raw snapshot directory."""
    snapshot_dir = RAW_DIR / utc_date().isoformat()
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    target = snapshot_dir / f"event-live-{event_id}.json"
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    logger.info("Saved event-live snapshot: %s", target)
    return target


def collect_snapshots() -> int:
    """Fetch bootstrap, fixtures, and finished/current event-live snapshots."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    failures = 0
    bootstrap_data: Any = None
    try:
        for name, endpoint in SNAPSHOT_ENDPOINTS.items():
            try:
                data = fetch_json(session, f"{API_BASE}/{endpoint}")
                save_snapshot(name, data)
                if name == "bootstrap-static":
                    bootstrap_data = data
            except (requests.RequestException, RuntimeError, OSError, ValueError):
                failures += 1
                logger.exception("Failed to collect %s", name)

        if isinstance(bootstrap_data, dict):
            events = [
                int(ev["id"])
                for ev in bootstrap_data.get("events", [])
                if isinstance(ev, dict)
                and ev.get("id") is not None
                and (ev.get("finished") or ev.get("is_current"))
            ]
            for event_id in events:
                try:
                    live_data = fetch_json(session, f"{API_BASE}/event/{event_id}/live/")
                    save_event_live(event_id, live_data)
                except (requests.RequestException, RuntimeError, OSError, ValueError):
                    failures += 1
                    logger.exception("Failed to collect event-live-%s", event_id)
    finally:
        session.close()
    return 1 if failures else 0


def main() -> int:
    configure_logging()
    try:
        with RunLock(LOCK_PATH):
            return collect_snapshots()
    except RuntimeError:
        logger.exception("Raw-data collection could not start")
        return 1


if __name__ == "__main__":
    sys.exit(main())