"""Unified one-command startup script for FantasyLab."""

from __future__ import annotations

import argparse
import importlib
import logging
import os
from pathlib import Path
import sys
from typing import Sequence

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from jobs import run_pipeline

PROJECT_ROOT = Path(__file__).resolve().parent
SCHEMA_PATH = PROJECT_ROOT / "docs" / "schema.sql"
REQUIRED_MODULES = (
    "dotenv",
    "fastapi",
    "pandas",
    "psycopg",
    "requests",
    "sqlalchemy",
    "uvicorn",
)
CORE_TABLES = (
    "teams",
    "players",
    "fixtures",
    "player_gameweeks",
)

LOGGER = logging.getLogger("fantasylab.run")


def configure_logging() -> None:
    """Configure root logging for startup progress."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def check_dependencies(modules: Sequence[str] = REQUIRED_MODULES) -> None:
    """Verify that required Python packages are importable in the active environment."""
    missing: list[str] = []
    for module_name in modules:
        try:
            importlib.import_module(module_name)
        except ImportError:
            missing.append(module_name)

    if missing:
        raise RuntimeError(
            "Missing required Python packages in the current environment: "
            + ", ".join(missing)
            + ". Run 'pip install -r requirements.txt' in your virtual environment."
        )


def load_and_validate_env(env_path: Path | None = None) -> tuple[str, str]:
    """Load .env and validate required DATABASE_URL and SEASON variables."""
    target_env = env_path or (PROJECT_ROOT / ".env")
    if target_env.exists():
        load_dotenv(target_env)
    else:
        LOGGER.warning(".env file not found at %s; using process environment", target_env)

    database_url = os.environ.get("DATABASE_URL", "").strip()
    season = os.environ.get("SEASON", "").strip()

    missing: list[str] = []
    if not database_url:
        missing.append("DATABASE_URL")
    if not season:
        missing.append("SEASON")

    if missing:
        raise RuntimeError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + ". Set them in .env or the current shell."
        )

    return database_url, season


def verify_and_init_database(
    database_url: str,
    schema_path: Path = SCHEMA_PATH,
) -> None:
    """Verify PostgreSQL connectivity and apply docs/schema.sql if core tables are missing."""
    engine = create_engine(database_url)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))

            existing_rows = conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public'"
                )
            )
            existing_tables = {row[0] for row in existing_rows}

        missing_tables = [t for t in CORE_TABLES if t not in existing_tables]
        if missing_tables:
            if not schema_path.exists():
                raise RuntimeError(f"Schema file not found: {schema_path}")
            LOGGER.info(
                "Missing tables (%s); initialising schema from %s",
                ", ".join(missing_tables),
                schema_path.name,
            )
            schema_sql = schema_path.read_text(encoding="utf-8")
            with engine.begin() as conn:
                conn.exec_driver_sql(schema_sql)
            LOGGER.info("Database schema initialised successfully.")
        else:
            LOGGER.info("Database schema verified; all core tables exist.")
    except SQLAlchemyError as exc:
        raise RuntimeError(
            "Database connection or initialisation failed. "
            "Check that PostgreSQL is running and DATABASE_URL in .env is valid."
        ) from exc
    finally:
        engine.dispose()


def start_backend(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the FastAPI backend using Uvicorn."""
    import uvicorn

    LOGGER.info("Starting FantasyLab API at http://%s:%d", host, port)
    uvicorn.run("backend.app.main:app", host=host, port=port, reload=False)


def main(argv: Sequence[str] | None = None) -> int:
    """Run environment checks, DB init, optional data refresh, and start the backend."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh-data",
        action="store_true",
        help="Run the FPL data collection pipeline before starting the backend",
    )
    args = parser.parse_args(argv)

    configure_logging()
    try:
        LOGGER.info("Checking Python environment and dependencies...")
        check_dependencies()

        LOGGER.info("Loading and validating environment configuration...")
        database_url, season = load_and_validate_env()

        LOGGER.info("Verifying PostgreSQL connection and schema...")
        verify_and_init_database(database_url)

        if args.refresh_data:
            LOGGER.info("Running FPL data pipeline for season %s...", season)
            pipeline_exit = run_pipeline.main(["--season", season])
            if pipeline_exit != 0:
                LOGGER.error(
                    "Data pipeline failed with exit code %d; backend will not start.",
                    pipeline_exit,
                )
                return pipeline_exit

        start_backend()
        return 0
    except RuntimeError as exc:
        LOGGER.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        LOGGER.info("Shutdown requested by user.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
