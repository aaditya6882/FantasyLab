"""Fetch daily per-player element-summary snapshots from the FPL API."""

import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
import time
from datetime import date, datetime, timezone
from typing import Any

import requests


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PLAYER_DIR = RAW_DIR / "players"
LOG_DIR = PROJECT_ROOT / "logs"
LOCK_PATH = LOG_DIR / "fetch_player_histories.lock"
API_BASE = "https://fantasy.premierleague.com/api"
USER_AGENT = "FantasyLab-raw-data-collector/1.0 (academic project)"
REQUEST_TIMEOUT = 30
MAX_ATTEMPTS = 4
BACKOFF_SECONDS = 1.0
REQUEST_INTERVAL = 0.5

logger = logging.getLogger("fantasylab.fetch_player_histories")


def configure_logging() -> None:
    """Write rotating logs to the repository's logs directory and to the console."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = RotatingFileHandler(
        LOG_DIR / "fetch_player_histories.log",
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
            raise RuntimeError("Another fetch_player_histories.py run is active") from exc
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
    """Return the current UTC calendar date for the required daily filename."""
    value = now if now is not None else datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).date()


def history_path(player_id: int, snapshot_date: date) -> Path:
    """Build the daily player-history path without depending on the working directory."""
    return PLAYER_DIR / f"{player_id}_{snapshot_date:%Y%m%d}.json"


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


def get_player_ids(bootstrap: Any) -> list[int]:
    """Validate bootstrap-static and return its player IDs."""
    if not isinstance(bootstrap, dict) or not isinstance(bootstrap.get("elements"), list):
        raise ValueError("bootstrap-static response does not contain an elements list")

    player_ids = []
    for player in bootstrap["elements"]:
        if not isinstance(player, dict) or not isinstance(player.get("id"), int):
            raise ValueError("bootstrap-static contains a player without an integer id")
        if player["id"] <= 0:
            raise ValueError("bootstrap-static contains a non-positive player id")
        player_ids.append(player["id"])
    if not player_ids:
        raise ValueError("bootstrap-static contains no players")
    return player_ids


def save_history(player_id: int, snapshot_date: date, data: Any) -> Path:
    """Save a player's response once per UTC day; never replace an existing snapshot."""
    PLAYER_DIR.mkdir(parents=True, exist_ok=True)
    target = history_path(player_id, snapshot_date)
    with target.open("x", encoding="utf-8") as snapshot:
        json.dump(data, snapshot, ensure_ascii=False, indent=2)
        snapshot.write("\n")
    logger.info("Saved player %s history: %s", player_id, target)
    return target


def collect_player_histories() -> int:
    """Fetch all histories, continuing after individual player failures."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    try:
        bootstrap = fetch_json(session, f"{API_BASE}/bootstrap-static/")
        player_ids = get_player_ids(bootstrap)
    except (requests.RequestException, RuntimeError, ValueError):
        session.close()
        logger.exception("Could not load player IDs from bootstrap-static")
        return 1

    snapshot_date = utc_date()
    downloaded = 0
    skipped = 0
    failed = 0
    try:
        for index, player_id in enumerate(player_ids):
            target = history_path(player_id, snapshot_date)
            if target.exists():
                skipped += 1
                logger.info("Already captured today's history for player %s; skipping", player_id)
                continue

            try:
                data = fetch_json(session, f"{API_BASE}/element-summary/{player_id}/")
                save_history(player_id, snapshot_date, data)
                downloaded += 1
            except (requests.RequestException, RuntimeError, OSError, ValueError):
                failed += 1
                logger.exception("Failed to fetch history for player %s; continuing", player_id)

            if index + 1 < len(player_ids):
                time.sleep(REQUEST_INTERVAL)
    finally:
        session.close()

    logger.info(
        "Player-history run finished: %d downloaded, %d already present, %d failed",
        downloaded,
        skipped,
        failed,
    )
    return 1 if failed and downloaded == 0 and skipped == 0 else 0


def main() -> int:
    configure_logging()
    try:
        with RunLock(LOCK_PATH):
            return collect_player_histories()
    except RuntimeError:
        logger.exception("Player-history collection could not start")
        return 1


if __name__ == "__main__":
    sys.exit(main())
