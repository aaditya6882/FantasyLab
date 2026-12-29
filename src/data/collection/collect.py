"""CLI entry point for collecting, harmonising, validating, and loading historical FPL seasons."""

from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path
from typing import Sequence

import requests
from sqlalchemy.engine import Engine

from src.core.config import PROJECT_ROOT, load_environment
from src.core.logging import configure_logging
from src.data.collection.github_client import (
    RAW_ROOT,
    discover_seasons,
    download_season_files,
    parse_season_folders,
)
from src.data.harmonise import (
    SeasonValidation,
    generate_validation_report,
    harmonise_merged_gw,
    read_csv_with_fallback,
    validate_season,
)
from src.db.connection import create_database_engine, database_url_from_environment
from src.db.history_repository import apply_migration_002, upsert_season_to_db

LOGGER = logging.getLogger("fantasylab.collect_history")

__all__ = [
    "SeasonValidation",
    "apply_migration_002",
    "discover_seasons",
    "download_season_files",
    "generate_validation_report",
    "harmonise_merged_gw",
    "main",
    "parse_season_folders",
    "read_csv_with_fallback",
    "upsert_season_to_db",
    "validate_season",
]


def main(argv: Sequence[str] | None = None) -> int:
    load_environment(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seasons", nargs="*", default=None, help="Optional list of seasons (e.g. 2022-23 2023-24)")
    parser.add_argument("--force", action="store_true", help="Re-download existing raw files")
    parser.add_argument("--skip-db", action="store_true", help="Skip loading into PostgreSQL")
    args = parser.parse_args(argv)

    configure_logging()

    engine: Engine | None = None
    if not args.skip_db:
        db_url = database_url_from_environment()
        if not db_url:
            raise RuntimeError("DATABASE_URL is not set; pass --skip-db or set DATABASE_URL in .env")
        engine = create_database_engine(db_url)
        apply_migration_002(engine)

    session = requests.Session()
    availability = discover_seasons(session, args.seasons)

    validations: list[SeasonValidation] = []
    for season, file_map in availability.items():
        dl_summary = download_season_files(session, season, file_map, force=args.force)
        LOGGER.info("Season %s download: %s", season, dl_summary)

        gw_path = RAW_ROOT / season / "gws" / "merged_gw.csv"
        if not gw_path.exists():
            LOGGER.warning("Skipping harmonisation for %s: missing gws/merged_gw.csv", season)
            continue

        gw_df = read_csv_with_fallback(gw_path, season=season)
        players_raw_path = RAW_ROOT / season / "players_raw.csv"
        teams_path = RAW_ROOT / season / "teams.csv"
        fixtures_path = RAW_ROOT / season / "fixtures.csv"

        players_raw_df = read_csv_with_fallback(players_raw_path, season=season) if players_raw_path.exists() else None
        teams_df = read_csv_with_fallback(teams_path, season=season) if teams_path.exists() else None
        fixtures_df = read_csv_with_fallback(fixtures_path, season=season) if fixtures_path.exists() else None

        harmonised_df, unmatched = harmonise_merged_gw(gw_df, season, players_raw_df, teams_df)
        validations.append(validate_season(harmonised_df, season, unmatched))

        if engine is not None:
            upsert_season_to_db(engine, season, harmonised_df, players_raw_df, teams_df, fixtures_df)
            LOGGER.info("Loaded %s into PostgreSQL (%d rows)", season, len(harmonised_df))

    print(generate_validation_report(validations))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
