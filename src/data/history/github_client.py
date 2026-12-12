"""GitHub API discovery and polite raw-file downloading for historical FPL seasons."""

from __future__ import annotations

import logging
from pathlib import Path
import re
import time
from typing import Any, Sequence

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RAW_ROOT = PROJECT_ROOT / "data" / "raw"

GITHUB_CONTENTS_URL = "https://api.github.com/repos/vaastav/Fantasy-Premier-League/contents/data"
RAW_BASE_URL = "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data"
USER_AGENT = "FantasyLab-HistoricalCollector/1.0"
REQUEST_SLEEP_SECONDS = 0.5
SEASON_PATTERN = re.compile(r"^(\d{4})-(\d{2})$")

TARGET_FILES = (
    "gws/merged_gw.csv",
    "players_raw.csv",
    "fixtures.csv",
    "teams.csv",
    "cleaned_players.csv",
)

LOGGER = logging.getLogger("fantasylab.collect_history")


def _request_with_backoff(
    session: requests.Session,
    url: str,
    *,
    method: str = "GET",
    max_retries: int = 4,
    timeout: int = 30,
) -> requests.Response:
    """Perform an HTTP request with exponential backoff and polite rate limiting."""
    headers = {"User-Agent": USER_AGENT}
    for attempt in range(max_retries):
        try:
            resp = session.request(method, url, headers=headers, timeout=timeout)
            if resp.status_code in (429, 500, 502, 503, 504):
                wait = (2**attempt) * 1.0
                LOGGER.warning("HTTP %s for %s; retrying in %.1fs", resp.status_code, url, wait)
                time.sleep(wait)
                continue
            time.sleep(REQUEST_SLEEP_SECONDS)
            return resp
        except requests.RequestException as exc:
            if attempt == max_retries - 1:
                raise
            wait = (2**attempt) * 1.0
            LOGGER.warning("Request error (%s) for %s; retrying in %.1fs", exc, url, wait)
            time.sleep(wait)
    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts")


def parse_season_folders(contents_json: list[dict[str, Any]]) -> list[str]:
    """Extract sorted YYYY-YY season folder names from 2016-17 onward."""
    seasons: list[str] = []
    for item in contents_json:
        if item.get("type") != "dir":
            continue
        name = str(item.get("name", ""))
        match = SEASON_PATTERN.match(name)
        if match and int(match.group(1)) >= 2016:
            seasons.append(name)
    return sorted(seasons)


def discover_seasons(
    session: requests.Session,
    selected_seasons: Sequence[str] | None = None,
) -> dict[str, dict[str, bool]]:
    """Discover available seasons via GitHub API and check which target files exist."""
    resp = _request_with_backoff(session, GITHUB_CONTENTS_URL)
    resp.raise_for_status()
    seasons = parse_season_folders(resp.json())
    if selected_seasons:
        wanted = set(selected_seasons)
        seasons = [s for s in seasons if s in wanted]

    availability: dict[str, dict[str, bool]] = {}
    for season in seasons:
        file_map: dict[str, bool] = {}
        for rel_path in TARGET_FILES:
            raw_url = f"{RAW_BASE_URL}/{season}/{rel_path}"
            head_resp = _request_with_backoff(session, raw_url, method="HEAD")
            file_map[rel_path] = head_resp.status_code == 200
        availability[season] = file_map
        LOGGER.info("Discovered %s: %s", season, {k: v for k, v in file_map.items() if v})
    return availability


def download_season_files(
    session: requests.Session,
    season: str,
    file_map: dict[str, bool],
    raw_root: Path = RAW_ROOT,
    force: bool = False,
) -> dict[str, list[str]]:
    """Download untouched raw files for one season into data/raw/{season}/{filename}."""
    downloaded: list[str] = []
    skipped: list[str] = []
    missing: list[str] = []

    for rel_path, exists in file_map.items():
        if not exists:
            missing.append(rel_path)
            continue
        dest = raw_root / season / rel_path
        if dest.exists() and not force:
            skipped.append(rel_path)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = f"{RAW_BASE_URL}/{season}/{rel_path}"
        resp = _request_with_backoff(session, url, method="GET")
        resp.raise_for_status()
        dest.write_bytes(resp.content)
        downloaded.append(rel_path)

    return {"downloaded": downloaded, "skipped": skipped, "missing": missing}
