"""Run the FPL fetch, database-load, and cleaning steps in order."""

import argparse
import logging
import os
from pathlib import Path
import subprocess
import sys
from typing import Sequence

from src.core.config import PROJECT_ROOT, load_environment
from src.core.logging import configure_logging
from src.db.snapshot_repository import find_latest_snapshot


LOGGER = logging.getLogger("fantasylab.pipeline")


def run_step(name: str, command: Sequence[str]) -> bool:
    """Run one pipeline command and log its success or failure."""
    LOGGER.info("Starting pipeline step: %s", name)
    try:
        result = subprocess.run(command, cwd=PROJECT_ROOT, check=False)
    except OSError:
        LOGGER.exception("Pipeline step could not start: %s", name)
        return False

    if result.returncode:
        LOGGER.error(
            "Pipeline step failed: %s (exit code %d)",
            name,
            result.returncode,
        )
        return False
    LOGGER.info("Pipeline step completed: %s", name)
    return True


def main(argv: Sequence[str] | None = None) -> int:
    """Run fetchers, load metadata, then clean and persist player statistics."""
    load_environment(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--season",
        default=os.environ.get("SEASON"),
        help="season label (or set the SEASON environment variable)",
    )
    args = parser.parse_args(argv)
    if not args.season:
        parser.error("provide --season or set the SEASON environment variable")
    if not os.environ.get("DATABASE_URL"):
        parser.error("set DATABASE_URL in the environment or local .env file")

    configure_logging()
    python = sys.executable
    fetch_steps = (
        ("bootstrap and fixtures fetch", [python, "-m", "src.data.fetch"]),
        ("player histories fetch", [python, "-m", "src.data.collection.fetch_player_histories"]),
    )
    for name, command in fetch_steps:
        if not run_step(name, command):
            return 1

    try:
        snapshot_dir = find_latest_snapshot()
    except FileNotFoundError:
        LOGGER.exception("Could not locate a complete snapshot after fetch")
        return 1

    load_command = [
        python,
        "-m",
        "src.data.load",
        "--snapshot",
        str(snapshot_dir),
        "--season",
        args.season,
    ]
    clean_command = [
        python,
        "-m",
        "src.data.clean",
        "--snapshot",
        str(snapshot_dir),
        "--season",
        args.season,
    ]
    for name, command in (
        ("metadata and fixtures database load", load_command),
        ("clean and persist player statistics", clean_command),
    ):
        if not run_step(name, command):
            return 1

    feature_command = [
        python,
        "-m",
        "src.features.build_multi_season_features",
    ]
    if not run_step("build leakage-safe multi-season features", feature_command):
        return 1

    evaluation_command = [
        python,
        "-m",
        "src.ml.evaluate",
        "--target-season",
        args.season,
    ]
    if not run_step("train and evaluate current-season ML model", evaluation_command):
        return 1

    current_model_command = [
        python,
        "-m",
        "src.ml.train",
        "--output-dir",
        str(PROJECT_ROOT / "models"),
        "--target-season",
        args.season,
    ]
    if not run_step("fit deployable model for current season", current_model_command):
        return 1

    LOGGER.info("Pipeline completed successfully for %s", snapshot_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
