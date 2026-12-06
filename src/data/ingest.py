"""Load FPL historical CSVs and API JSON into PostgreSQL."""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from sqlalchemy import (
    Boolean,
    Column,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Connection

LOGGER = logging.getLogger("fantasylab.ingest")
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
SEASON_PATTERN = re.compile(r"^\d{4}-\d{2,4}$")
MISSING_VALUES = {"", "-", "nan", "none", "null", "na", "n/a"}
BATCH_SIZE = 500

metadata = MetaData()

teams = Table(
    "teams",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", Text),
    Column("short_name", String(3)),
    Column("strength", SmallInteger),
    Column("strength_overall_home", SmallInteger),
    Column("strength_overall_away", SmallInteger),
    Column("strength_attack_home", SmallInteger),
    Column("strength_attack_away", SmallInteger),
    Column("strength_defence_home", SmallInteger),
    Column("strength_defence_away", SmallInteger),
)

players = Table(
    "players",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("season", String(9), primary_key=True),
    Column("first_name", Text),
    Column("second_name", Text),
    Column("team_id", ForeignKey("teams.id")),
    Column("position", String(3)),
    Column("now_cost", Numeric(4, 1)),
)

fixtures = Table(
    "fixtures",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("season", String(9), primary_key=True),
    Column("gameweek", SmallInteger),
    Column("home_team_id", ForeignKey("teams.id")),
    Column("away_team_id", ForeignKey("teams.id")),
    Column("home_difficulty", SmallInteger),
    Column("away_difficulty", SmallInteger),
    Column("kickoff_time", DateTime(timezone=True)),
)

gameweek_stats = Table(
    "gameweek_stats",
    metadata,
    Column("player_id", Integer, primary_key=True),
    Column("season", String(9), primary_key=True),
    Column("gameweek", SmallInteger, primary_key=True),
    Column("fixture_id", Integer),
    Column(
        "fixture_key",
        Integer,
        Computed("COALESCE(fixture_id, -1)", persisted=True),
        primary_key=True,
    ),
    Column("minutes", SmallInteger),
    Column("total_points", SmallInteger),
    Column("goals_scored", SmallInteger),
    Column("assists", SmallInteger),
    Column("clean_sheets", SmallInteger),
    Column("bonus", SmallInteger),
    Column("bps", SmallInteger),
    Column("influence", Numeric),
    Column("creativity", Numeric),
    Column("threat", Numeric),
    Column("ict_index", Numeric),
    Column("expected_goals", Numeric),
    Column("expected_assists", Numeric),
    Column("value", Numeric(4, 1)),
    Column("was_home", Boolean),
    Column("opponent_team_id", ForeignKey("teams.id")),
    ForeignKeyConstraint(
        ["player_id", "season"],
        ["players.id", "players.season"],
    ),
    ForeignKeyConstraint(
        ["fixture_id", "season"],
        ["fixtures.id", "fixtures.season"],
    ),
)

Index("ix_players_team_id", players.c.team_id)
Index("ix_fixtures_season_gameweek", fixtures.c.season, fixtures.c.gameweek)
Index(
    "ix_gameweek_stats_player_season_gameweek",
    gameweek_stats.c.player_id,
    gameweek_stats.c.season,
    gameweek_stats.c.gameweek,
)
Index("ix_gameweek_stats_season_gameweek", gameweek_stats.c.season, gameweek_stats.c.gameweek)


def _clean(value: Any) -> Any:
    """Convert CSV/JSON missing-value spellings into Python None."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if value.lower() in MISSING_VALUES:
            return None
    return value


def _integer(value: Any) -> int | None:
    value = _clean(value)
    if value is None:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return None


def _number(value: Any) -> Decimal | None:
    value = _clean(value)
    if value is None:
        return None
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def convert_price(value: Any) -> Decimal | None:
    """Convert FPL prices in tenths (for example 55) to pounds (5.5)."""
    price = _number(value)
    return price / Decimal(10) if price is not None else None


def _boolean(value: Any) -> bool | None:
    value = _clean(value)
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    if str(value).lower() in {"true", "1", "yes"}:
        return True
    if str(value).lower() in {"false", "0", "no"}:
        return False
    return None


def _datetime(value: Any) -> datetime | None:
    value = _clean(value)
    if value is None:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def normalise_gameweek_stat(row: Mapping[str, Any], season: str) -> dict[str, Any]:
    """Map a historical/API-style player row to the database column names."""
    aliases = {
        "player_id": ("player_id", "element"),
        "gameweek": ("gameweek", "round", "event"),
        "fixture_id": ("fixture_id", "fixture"),
        "opponent_team_id": ("opponent_team_id", "opponent_team"),
    }

    def field(name: str) -> Any:
        for candidate in aliases.get(name, (name,)):
            if candidate in row:
                return _clean(row[candidate])
        return None

    result: dict[str, Any] = {
        "player_id": _integer(field("player_id")),
        "season": season,
        "gameweek": _integer(field("gameweek")),
        "fixture_id": _integer(field("fixture_id")),
        "minutes": _integer(field("minutes")),
        "total_points": _integer(field("total_points")),
        "goals_scored": _integer(field("goals_scored")),
        "assists": _integer(field("assists")),
        "clean_sheets": _integer(field("clean_sheets")),
        "bonus": _integer(field("bonus")),
        "bps": _integer(field("bps")),
        "influence": _number(field("influence")),
        "creativity": _number(field("creativity")),
        "threat": _number(field("threat")),
        "ict_index": _number(field("ict_index")),
        "expected_goals": _number(field("expected_goals")),
        "expected_assists": _number(field("expected_assists")),
        "value": convert_price(field("value")),
        "was_home": _boolean(field("was_home")),
        "opponent_team_id": _integer(field("opponent_team_id")),
    }
    return result


def _field(row: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in row:
            return _clean(row[name])
    return None


def _team_row(row: Mapping[str, Any]) -> dict[str, Any] | None:
    team_id = _integer(_field(row, "id", "team_id"))
    if team_id is None:
        return None
    return {
        "id": team_id,
        "name": _field(row, "name"),
        "short_name": _field(row, "short_name"),
        **{
            key: _integer(_field(row, key))
            for key in (
                "strength",
                "strength_overall_home",
                "strength_overall_away",
                "strength_attack_home",
                "strength_attack_away",
                "strength_defence_home",
                "strength_defence_away",
            )
        },
    }


def _player_row(
    row: Mapping[str, Any],
    season: str,
    position_names: Mapping[int, str] | None = None,
) -> dict[str, Any] | None:
    player_id = _integer(_field(row, "id", "player_id", "element"))
    if player_id is None:
        return None
    raw_position = _field(row, "position")
    if raw_position is None:
        position_id = _integer(_field(row, "element_type"))
        raw_position = (position_names or {}).get(
            position_id or 0, {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}.get(position_id or 0)
        )
    return {
        "id": player_id,
        "season": season,
        "first_name": _field(row, "first_name"),
        "second_name": _field(row, "second_name"),
        "team_id": _integer(_field(row, "team_id", "team")),
        "position": raw_position,
        "now_cost": convert_price(_field(row, "now_cost")),
    }


def _fixture_row(row: Mapping[str, Any], season: str) -> dict[str, Any] | None:
    fixture_id = _integer(_field(row, "id", "fixture_id"))
    if fixture_id is None:
        return None
    return {
        "id": fixture_id,
        "season": season,
        "gameweek": _integer(_field(row, "gameweek", "event")),
        "home_team_id": _integer(_field(row, "home_team_id", "team_h")),
        "away_team_id": _integer(_field(row, "away_team_id", "team_a")),
        "home_difficulty": _integer(
            _field(row, "home_difficulty", "team_h_difficulty")
        ),
        "away_difficulty": _integer(
            _field(row, "away_difficulty", "team_a_difficulty")
        ),
        "kickoff_time": _datetime(_field(row, "kickoff_time")),
    }


def _read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        reader.fieldnames = [
            name.strip().lower() if name else name for name in (reader.fieldnames or [])
        ]
        return [
            {
                (key.strip().lower() if key else key): value
                for key, value in row.items()
            }
            for row in reader
        ]


def _season_directories(raw_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in raw_dir.iterdir()
        if path.is_dir() and SEASON_PATTERN.match(path.name)
    ) if raw_dir.exists() else []


def _current_season(today: date | None = None) -> str:
    today = today or date.today()
    start_year = today.year if today.month >= 8 else today.year - 1
    return f"{start_year}-{(start_year + 1) % 100:02d}"


def _load_dotenv(path: Path) -> None:
    """Read simple KEY=value entries without overwriting the process environment."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        if not separator:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


def _upsert(
    connection: Connection,
    table: Table,
    rows: Iterable[Mapping[str, Any]],
) -> int:
    """Bulk-upsert rows, collapsing duplicate natural keys in each source batch."""
    primary_keys = [column.name for column in table.primary_key.columns]
    unique_rows: dict[tuple[Any, ...], dict[str, Any]] = {}
    allowed_columns = set(table.columns.keys())
    for source_row in rows:
        row = {key: value for key, value in source_row.items() if key in allowed_columns}
        key_values = []
        for name in primary_keys:
            column = table.c[name]
            if column.computed is not None:
                # The generated fixture key gives missing fixture IDs a stable upsert key.
                key_values.append(row.get("fixture_id") if row.get("fixture_id") is not None else -1)
            else:
                key_values.append(row.get(name))
        key = tuple(key_values)
        if any(value is None for value in key):
            LOGGER.warning("Skipping %s row with missing primary key: %s", table.name, row)
            continue
        unique_rows[key] = row

    values = list(unique_rows.values())
    if not values:
        return 0

    if connection.dialect.name == "postgresql":
        insert = postgresql_insert
    elif connection.dialect.name == "sqlite":
        insert = sqlite_insert
    else:
        raise RuntimeError(f"Unsupported database dialect: {connection.dialect.name}")

    affected = 0
    for start in range(0, len(values), BATCH_SIZE):
        batch = values[start : start + BATCH_SIZE]
        statement = insert(table).values(batch)
        update_columns = {
            column.name: statement.excluded[column.name]
            for column in table.columns
            if column.name not in primary_keys and column.computed is None
        }
        statement = statement.on_conflict_do_update(
            index_elements=[table.c[name] for name in primary_keys],
            set_=update_columns,
        )
        result = connection.execute(statement)
        affected += result.rowcount or 0
    return affected


def _ingest_historical(
    raw_dir: Path,
    season_dirs: Sequence[Path],
    fallback_season: str,
) -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[dict[str, Any]]] = {
        "teams": [],
        "players": [],
        "fixtures": [],
        "gameweek_stats": [],
    }
    for season_dir in season_dirs:
        season = season_dir.name
        for filename in ("teams.csv", "players_raw.csv", "fixtures.csv"):
            path = season_dir / filename
            if not path.is_file():
                continue
            source_rows = _read_csv(path)
            if filename == "teams.csv":
                rows["teams"].extend(
                    team_row for row in source_rows if (team_row := _team_row(row)) is not None
                )
            elif filename == "players_raw.csv":
                rows["players"].extend(
                    player_row
                    for row in source_rows
                    if (player_row := _player_row(row, season)) is not None
                )
            else:
                rows["fixtures"].extend(
                    fixture_row
                    for row in source_rows
                    if (fixture_row := _fixture_row(row, season)) is not None
                )

        gameweek_dir = season_dir / "gws"
        merged = gameweek_dir / "merged_gw.csv"
        if merged.is_file():
            gameweek_files = [merged]
        elif gameweek_dir.is_dir():
            gameweek_files = sorted(gameweek_dir.glob("gw*.csv"))
        else:
            gameweek_files = []
        for path in gameweek_files:
            for row in _read_csv(path):
                stat = normalise_gameweek_stat(row, season)
                if stat["player_id"] is None or stat["gameweek"] is None:
                    LOGGER.warning("Skipping gameweek row without player/gameweek in %s", path)
                    continue
                rows["gameweek_stats"].append(stat)

    # Some local exports place a single season's CSVs directly under data/raw.
    if not season_dirs:
        season = fallback_season
        for filename in ("teams.csv", "players_raw.csv", "fixtures.csv"):
            path = raw_dir / filename
            if not path.is_file():
                continue
            source_rows = _read_csv(path)
            if filename == "teams.csv":
                rows["teams"].extend(
                    team_row for row in source_rows if (team_row := _team_row(row)) is not None
                )
            elif filename == "players_raw.csv":
                rows["players"].extend(
                    player_row
                    for row in source_rows
                    if (player_row := _player_row(row, season)) is not None
                )
            else:
                rows["fixtures"].extend(
                    fixture_row
                    for row in source_rows
                    if (fixture_row := _fixture_row(row, season)) is not None
                )
        gameweek_dir = raw_dir / "gws"
        if (gameweek_dir / "merged_gw.csv").is_file():
            gameweek_files = [gameweek_dir / "merged_gw.csv"]
        elif gameweek_dir.is_dir():
            gameweek_files = sorted(gameweek_dir.glob("gw*.csv"))
        else:
            gameweek_files = []
        for path in gameweek_files:
            for row in _read_csv(path):
                stat = normalise_gameweek_stat(row, season)
                if stat["player_id"] is None or stat["gameweek"] is None:
                    LOGGER.warning("Skipping gameweek row without player/gameweek in %s", path)
                    continue
                rows["gameweek_stats"].append(stat)
    return rows


def _load_api_json(
    bootstrap_path: Path,
    fixtures_path: Path,
    season: str,
) -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[dict[str, Any]]] = {
        "teams": [],
        "players": [],
        "fixtures": [],
        "gameweek_stats": [],
    }
    position_names: dict[int, str] = {}
    if bootstrap_path.is_file():
        payload = json.loads(bootstrap_path.read_text(encoding="utf-8"))
        position_names = {
            int(item["id"]): item["singular_name_short"]
            for item in payload.get("element_types", [])
            if item.get("id") is not None and item.get("singular_name_short")
        }
        rows["teams"].extend(
            team for item in payload.get("teams", []) if (team := _team_row(item)) is not None
        )
        rows["players"].extend(
            player
            for item in payload.get("elements", [])
            if (player := _player_row(item, season, position_names)) is not None
        )

    if fixtures_path.is_file():
        payload = json.loads(fixtures_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payload = payload.get("fixtures", [])
        rows["fixtures"].extend(
            fixture
            for item in payload
            if (fixture := _fixture_row(item, season)) is not None
        )
    return rows


def ingest(
    database_url: str,
    raw_dir: Path = RAW_DIR,
    season: str | None = None,
    bootstrap_path: Path | None = None,
    fixtures_path: Path | None = None,
) -> dict[str, int]:
    season_dirs = _season_directories(raw_dir)
    bootstrap_path = bootstrap_path or raw_dir / "bootstrap-static.json"
    fixtures_path = fixtures_path or raw_dir / "fixtures.json"
    api_season = season or os.environ.get("FPL_SEASON") or _current_season()

    historical = _ingest_historical(
        raw_dir,
        season_dirs,
        season or os.environ.get("FPL_SEASON") or _current_season(),
    )
    api_rows = _load_api_json(bootstrap_path, fixtures_path, api_season)
    has_historical = any(historical.values())
    has_api = any(api_rows.values())
    if not has_historical and not has_api:
        raise FileNotFoundError(
            f"No supported FPL CSV or JSON data found under {raw_dir}"
        )

    combined = {
        name: historical[name] + api_rows[name]
        for name in ("teams", "players", "fixtures", "gameweek_stats")
    }
    counts: dict[str, int] = {}
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            metadata.create_all(connection)
            for name in ("teams", "players", "fixtures", "gameweek_stats"):
                counts[name] = _upsert(connection, globals()[name], combined[name])
                LOGGER.info("%s: %d rows upserted", name, counts[name])
    finally:
        engine.dispose()
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--season", help="Season for API/root-level exports, e.g. 2025-26")
    parser.add_argument(
        "--api-json",
        type=Path,
        help="bootstrap-static.json produced by the API exploration script",
    )
    parser.add_argument(
        "--fixtures-json",
        type=Path,
        help="fixtures.json produced by the API exploration script",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    _load_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        parser.error("DATABASE_URL must be set in .env or the process environment")
    try:
        ingest(
            database_url,
            raw_dir=args.raw_dir,
            season=args.season,
            bootstrap_path=args.api_json,
            fixtures_path=args.fixtures_json,
        )
    except Exception:
        LOGGER.exception("FPL ingestion failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
