"""Load snapshot metadata and fixtures into PostgreSQL using idempotent upserts."""

import argparse
import json
import logging
import os
from pathlib import Path
import sys
from typing import Any, Sequence

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from src.core.config import load_environment
from src.core.logging import configure_logging
from src.db.connection import create_database_engine, database_url_from_environment

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
LOGGER = logging.getLogger("fantasylab.load_db")


def upsert(conn: Any, sql: str, rows: list[dict[str, Any]], label: str) -> int:
    """Execute an idempotent upsert batch and return its input row count."""
    if rows:
        conn.execute(text(sql), rows)
    LOGGER.info("%s: %d rows", label, len(rows))
    return len(rows)


def load_snapshot(engine: Engine, snapshot_dir: Path, season: str) -> dict[str, int]:
    """Upsert teams, players, player seasons, and fixtures from one raw snapshot."""
    bootstrap = json.loads(
        (snapshot_dir / "bootstrap-static.json").read_text(encoding="utf-8")
    )
    fixtures = json.loads((snapshot_dir / "fixtures.json").read_text(encoding="utf-8"))
    positions = {
        position["id"]: position["singular_name_short"]
        for position in bootstrap["element_types"]
    }

    counts: dict[str, int] = {}
    with engine.begin() as conn:
        counts["teams"] = upsert(
            conn,
            """
            INSERT INTO teams (season, id, name, short_name, strength)
            VALUES (:season, :id, :name, :short_name, :strength)
            ON CONFLICT (season, id) DO UPDATE SET
                name = EXCLUDED.name,
                short_name = EXCLUDED.short_name,
                strength = EXCLUDED.strength
            """,
            [
                {
                    "season": season,
                    **{key: team[key] for key in ("id", "name", "short_name", "strength")},
                }
                for team in bootstrap["teams"]
            ],
            "teams",
        )
        counts["players"] = upsert(
            conn,
            """
            INSERT INTO players (code, first_name, second_name, web_name)
            VALUES (:code, :first_name, :second_name, :web_name)
            ON CONFLICT (code) DO UPDATE SET
                first_name = EXCLUDED.first_name,
                second_name = EXCLUDED.second_name,
                web_name = EXCLUDED.web_name
            """,
            [
                {key: player[key] for key in ("code", "first_name", "second_name", "web_name")}
                for player in bootstrap["elements"]
            ],
            "players",
        )
        counts["player_seasons"] = upsert(
            conn,
            """
            INSERT INTO player_seasons
                (season, element_id, code, team_id, position, now_cost)
            VALUES
                (:season, :element_id, :code, :team_id, :position, :now_cost)
            ON CONFLICT (season, element_id) DO UPDATE SET
                team_id = EXCLUDED.team_id,
                position = EXCLUDED.position,
                now_cost = EXCLUDED.now_cost
            """,
            [
                {
                    "season": season,
                    "element_id": player["id"],
                    "code": player["code"],
                    "team_id": player["team"],
                    "position": positions[player["element_type"]],
                    "now_cost": player["now_cost"],
                }
                for player in bootstrap["elements"]
            ],
            "player_seasons",
        )
        counts["fixtures"] = upsert(
            conn,
            """
            INSERT INTO fixtures (
                season, id, gameweek, home_team_id, away_team_id,
                home_difficulty, away_difficulty, home_score, away_score,
                kickoff_time, finished
            )
            VALUES (
                :season, :id, :event, :team_h, :team_a,
                :team_h_difficulty, :team_a_difficulty, :team_h_score,
                :team_a_score, :kickoff_time, :finished
            )
            ON CONFLICT (season, id) DO UPDATE SET
                gameweek = EXCLUDED.gameweek,
                home_score = EXCLUDED.home_score,
                away_score = EXCLUDED.away_score,
                kickoff_time = EXCLUDED.kickoff_time,
                finished = EXCLUDED.finished
            """,
            [
                {
                    "season": season,
                    **{
                        key: fixture.get(key)
                        for key in (
                            "id",
                            "event",
                            "team_h",
                            "team_a",
                            "team_h_difficulty",
                            "team_a_difficulty",
                            "team_h_score",
                            "team_a_score",
                            "kickoff_time",
                            "finished",
                        )
                    },
                }
                for fixture in fixtures
            ],
            "fixtures",
        )
    return counts


def find_latest_snapshot(raw_dir: Path = RAW_DIR) -> Path:
    """Find the latest dated directory containing both required raw files."""
    snapshots = sorted(
        path
        for path in raw_dir.iterdir()
        if path.is_dir()
        and (path / "bootstrap-static.json").is_file()
        and (path / "fixtures.json").is_file()
    ) if raw_dir.exists() else []
    if not snapshots:
        raise FileNotFoundError(f"No complete raw snapshot found under {raw_dir}")
    return snapshots[-1]


def main(argv: Sequence[str] | None = None) -> int:
    """Load one snapshot; configuration is read only when the command is run."""
    load_environment(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="raw snapshot directory")
    parser.add_argument(
        "--season",
        default=os.environ.get("SEASON"),
        help="season label (or set the SEASON environment variable)",
    )
    args = parser.parse_args(argv)
    if not args.season:
        parser.error("provide --season or set the SEASON environment variable")
    database_url = database_url_from_environment()
    if not database_url:
        parser.error("set DATABASE_URL in the environment or local .env file")

    try:
        snapshot_dir = args.snapshot or find_latest_snapshot()
        engine = create_database_engine(database_url)
        try:
            load_snapshot(engine, snapshot_dir, args.season)
        finally:
            engine.dispose()
    except (OSError, json.JSONDecodeError, KeyError, SQLAlchemyError, ValueError):
        LOGGER.exception("Database load failed")
        return 1
    LOGGER.info("Loaded snapshot %s for season %s", snapshot_dir, args.season)
    return 0


if __name__ == "__main__":
    configure_logging()
    sys.exit(main())
