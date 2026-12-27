"""Run the FPL fetch, database-load, and cleaning steps in order."""

import argparse
import logging
import os
from pathlib import Path
import subprocess
import sys
from typing import Sequence

from dotenv import load_dotenv

if __package__:
    from .load_db import find_latest_snapshot
else:
    from load_db import find_latest_snapshot


PROJECT_ROOT = Path(__file__).resolve().parents[1]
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
    load_dotenv(PROJECT_ROOT / ".env")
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

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    python = sys.executable
    fetch_steps = (
        ("bootstrap and fixtures fetch", [python, str(PROJECT_ROOT / "jobs" / "fetch_raw.py")]),
        ("player histories fetch", [python, str(PROJECT_ROOT / "jobs" / "fetch_player_histories.py")]),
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
        str(PROJECT_ROOT / "jobs" / "load_db.py"),
        "--snapshot",
        str(snapshot_dir),
        "--season",
        args.season,
    ]
    clean_command = [
        python,
        str(PROJECT_ROOT / "src" / "data" / "clean.py"),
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
        str(PROJECT_ROOT / "ml" / "features" / "build_multi_season_features.py"),
    ]
    if not run_step("build leakage-safe multi-season features", feature_command):
        return 1

    evaluation_command = [
        python,
        "-m",
        "ml.prediction.evaluation",
        "--target-season",
        args.season,
    ]
    if not run_step("train and evaluate current-season ML model", evaluation_command):
        return 1

    current_model_command = [
        python,
        str(PROJECT_ROOT / "ml" / "training" / "train_regressor.py"),
        "--output-dir",
        str(PROJECT_ROOT / "ml" / "training" / "artifacts"),
        "--target-season",
        args.season,
    ]
    if not run_step("fit deployable model for current season", current_model_command):
        return 1

    LOGGER.info("Pipeline completed successfully for %s", snapshot_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
