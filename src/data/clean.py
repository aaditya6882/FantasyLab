"""Clean FPL fixture histories while preserving fixture-level and GW-level data."""

from __future__ import annotations

import argparse
import json
import logging
import os
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
from sqlalchemy import text

from src.core.logging import configure_logging
from src.db.connection import create_database_engine


LOGGER = logging.getLogger("fantasylab.clean")
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
POSITION_ALIASES = {"GKP": "GK", "GK": "GK", "DEF": "DEF", "MID": "MID", "FWD": "FWD"}
COUNT_COLUMNS = (
    "minutes",
    "total_points",
    "goals_scored",
    "assists",
    "clean_sheets",
    "goals_conceded",
    "own_goals",
    "penalties_saved",
    "penalties_missed",
    "yellow_cards",
    "red_cards",
    "saves",
    "bonus",
    "bps",
    "clearances_blocks_interceptions",
    "recoveries",
    "tackles",
    "defensive_contribution",
    "starts",
)
DECIMAL_COLUMNS = (
    "influence",
    "creativity",
    "threat",
    "ict_index",
    "expected_goals",
    "expected_assists",
    "expected_goal_involvements",
    "expected_goals_conceded",
)
ADDITIVE_COLUMNS = COUNT_COLUMNS + DECIMAL_COLUMNS
MISSING_STRINGS = {"", "-", "nan", "none", "null", "na", "n/a"}


@dataclass
class QualityReport:
    """Track every issue, row-count change, and action taken during cleaning."""

    input_rows: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def record(self, key: str, count: int, reason: str) -> None:
        """Record a non-zero count and its reason/action."""
        if count:
            self.counts[key] = self.counts.get(key, 0) + count
            self.issues.append(f"{key}: {count} row/value(s) — {reason}")
            LOGGER.info("%s: %d (%s)", key, count, reason)


@dataclass
class CleanedData:
    """Fixture-level cleaned rows, player-gameweek aggregates, and audit details."""

    fixtures: pd.DataFrame
    gameweeks: pd.DataFrame
    report: QualityReport


def standardize_name(value: Any) -> str | None:
    """Normalize Unicode, trim whitespace, and collapse repeated spaces."""
    if value is None or pd.isna(value):
        return None
    name = unicodedata.normalize("NFC", str(value))
    name = " ".join(name.split())
    return name or None


def standardize_position(value: Any) -> str | None:
    """Map FPL's GKP label to GK and normalize position casing."""
    name = standardize_name(value)
    return POSITION_ALIASES.get(name.upper()) if name else None


def _numeric(series: pd.Series, column: str, report: QualityReport) -> pd.Series:
    original = series.copy()
    cleaned = series.map(
        lambda value: None
        if isinstance(value, str) and value.strip().lower() in MISSING_STRINGS
        else value
    )
    converted = pd.to_numeric(cleaned, errors="coerce")
    invalid = original.notna() & converted.isna() & cleaned.notna()
    report.record(
        f"numeric_{column}_values_parsed",
        int(converted.notna().sum()),
        "parsed numeric values into a numeric dtype",
    )
    report.record(
        f"invalid_{column}",
        int(invalid.sum()),
        "converted unparseable numeric text to missing; values were not imputed",
    )
    return converted


def clean_fixture_rows(
    records: Sequence[Mapping[str, Any]],
    season: str,
    players: Mapping[int, Mapping[str, Any]],
    teams: Mapping[int, str],
    report: QualityReport | None = None,
    fixture_teams: Mapping[int, tuple[int, int]] | None = None,
) -> tuple[pd.DataFrame, QualityReport]:
    """Normalize, validate, and deduplicate raw player fixture-history records."""
    quality = report if report is not None else QualityReport()
    quality.input_rows += len(records)
    frame = pd.DataFrame.from_records(records)
    if frame.empty:
        return frame, quality

    frame["season"] = season
    frame["element_id"] = _numeric(frame["element"], "element", quality).astype("Int64")
    frame["fixture_id"] = _numeric(frame["fixture"], "fixture", quality).astype("Int64")
    frame["gameweek"] = _numeric(frame["round"], "gameweek", quality).astype("Int64")
    raw_kickoff = frame["kickoff_time"].copy()
    frame["kickoff_time"] = pd.to_datetime(raw_kickoff, errors="coerce", utc=True)
    bad_dates = raw_kickoff.notna() & frame["kickoff_time"].isna()
    quality.record("invalid_kickoff_time", int(bad_dates.sum()), "kept null timestamp; no date was inferred")
    quality.record(
        "timestamps_parsed",
        int(frame["kickoff_time"].notna().sum()),
        "parsed kickoff timestamps as timezone-aware UTC",
    )

    raw_was_home = frame["was_home"].copy()
    frame["was_home"] = raw_was_home.map(
        lambda value: value if isinstance(value, bool) else (
            True if str(value).strip().lower() in {"true", "1", "yes"}
            else False if str(value).strip().lower() in {"false", "0", "no"}
            else pd.NA
        )
    ).astype("boolean")
    invalid_boolean = raw_was_home.notna() & frame["was_home"].isna()
    quality.record(
        "invalid_was_home_values",
        int(invalid_boolean.sum()),
        "retained unrecognized boolean values as missing; did not infer home/away",
    )
    raw_price = _numeric(frame["value"], "value", quality)
    frame["price"] = raw_price / 10
    quality.record(
        "prices_converted_from_tenths",
        int(raw_price.notna().sum()),
        "converted FPL price values to £m",
    )
    for column in COUNT_COLUMNS + DECIMAL_COLUMNS:
        if column in frame:
            frame[column] = _numeric(frame[column], column, quality)
    for column in ("minutes", "total_points", "price", *DECIMAL_COLUMNS):
        if column in frame:
            missing_count = int(frame[column].isna().sum())
            quality.record(
                f"missing_{column}",
                missing_count,
                "retained as missing; no zero imputation because absence is not evidence of a zero",
            )

    required = frame[["element_id", "fixture_id", "gameweek"]].notna().all(axis=1)
    quality.record("missing_key_rows", int((~required).sum()), "dropped rows without player, fixture, or gameweek keys")
    frame = frame.loc[required].copy()

    player_ids = frame["element_id"].astype(int)
    frame["player_name"] = player_ids.map(
        lambda player_id: standardize_name(players.get(player_id, {}).get("web_name"))
    )
    frame["first_name"] = player_ids.map(
        lambda player_id: standardize_name(players.get(player_id, {}).get("first_name"))
    )
    frame["second_name"] = player_ids.map(
        lambda player_id: standardize_name(players.get(player_id, {}).get("second_name"))
    )
    frame["team_id"] = player_ids.map(
        lambda player_id: players.get(player_id, {}).get("team")
    ).astype("Int64")
    if fixture_teams:
        fixture_ids = frame["fixture_id"].astype(int)
        actual_team = fixture_ids.map(fixture_teams)
        home_team_ids = actual_team.map(
            lambda sides: sides[0] if isinstance(sides, (tuple, list)) else pd.NA
        )
        away_team_ids = actual_team.map(
            lambda sides: sides[1] if isinstance(sides, (tuple, list)) else pd.NA
        )
        historical_team_ids = home_team_ids.where(
            frame["was_home"].fillna(False), away_team_ids
        ).where(frame["was_home"].notna())
        frame["team_id"] = historical_team_ids.fillna(frame["team_id"]).astype("Int64")
    frame["team_name"] = frame["team_id"].map(
        lambda team_id: standardize_name(teams.get(int(team_id))) if pd.notna(team_id) else None
    )
    frame["position"] = player_ids.map(
        lambda player_id: standardize_position(
            players.get(player_id, {}).get("position")
            or players.get(player_id, {}).get("element_type_name")
        )
    )
    quality.record(
        "player_labels_standardized",
        int(frame["player_name"].notna().sum()),
        "trimmed/collapsed whitespace and normalized player-name Unicode to NFC",
    )
    quality.record(
        "team_labels_standardized",
        int(frame["team_name"].notna().sum()),
        "mapped fixture team IDs to canonical team names and normalized Unicode/whitespace",
    )
    quality.record(
        "unknown_player_metadata",
        int(frame["player_name"].isna().sum()),
        "retained rows with missing player metadata; descriptive fields remain missing",
    )
    for column in frame.columns:
        missing_count = int(frame[column].isna().sum())
        quality.record(
            f"missing_{column}",
            missing_count,
            "retained as missing; no default or zero imputation was applied",
        )

    assert isinstance(frame, pd.DataFrame)
    key = ["season", "element_id", "gameweek", "fixture_id"]
    duplicate_mask = frame.duplicated(subset=key, keep="first")
    quality.record("duplicate_fixture_rows", int(duplicate_mask.sum()), f"dropped duplicate keys {tuple(key)}")
    frame = frame.loc[~duplicate_mask].copy()

    invalid_minutes = frame["minutes"].notna() & ~frame["minutes"].between(0, 120)
    invalid_price = frame["price"].notna() & ~frame["price"].between(3.5, 15.5)
    invalid_points = frame["total_points"].notna() & ~frame["total_points"].between(-20, 30)
    frame["minutes_out_of_range"] = invalid_minutes.astype(bool)
    frame["price_out_of_range"] = invalid_price.astype(bool)
    frame["points_out_of_range"] = invalid_points.astype(bool)
    quality.record(
        "minutes_range_violations",
        int(invalid_minutes.sum()),
        "flagged minutes outside 0–120 and retained the source record for review",
    )
    quality.record(
        "price_range_violations",
        int(invalid_price.sum()),
        "flagged prices outside £3.5–£15.5 and retained the source record; this season contains higher observed prices",
    )
    quality.record(
        "points_range_violations",
        int(invalid_points.sum()),
        "flagged points outside -20–30 and retained the source record for review",
    )

    for column in COUNT_COLUMNS:
        if column in frame:
            frame[column] = frame[column].astype("Int64")
    frame["gameweek"] = frame["gameweek"].astype("Int64")
    frame["element_id"] = frame["element_id"].astype("Int64")
    frame["fixture_id"] = frame["fixture_id"].astype("Int64")
    return frame.sort_values(key).reset_index(drop=True), quality


def aggregate_gameweeks(fixtures: pd.DataFrame) -> pd.DataFrame:
    """Aggregate fixture records without collapsing double gameweeks."""
    if fixtures.empty:
        return pd.DataFrame(columns=["season", "element_id", "gameweek", "n_fixtures"])
    keys = ["season", "element_id", "gameweek"]
    aggregations: dict[str, Any] = {
        column: lambda values: values.sum(min_count=1)
        for column in ADDITIVE_COLUMNS
        if column in fixtures.columns
    }
    aggregations.update(
        {
            "fixture_id": "nunique",
            "price": "mean",
            "player_name": "first",
            "first_name": "first",
            "second_name": "first",
            "team_id": "last",
            "team_name": "last",
            "position": "first",
            "was_home": "mean",
            "minutes_out_of_range": "max",
            "price_out_of_range": "max",
            "points_out_of_range": "max",
        }
    )
    result = fixtures.groupby(keys, as_index=False, dropna=False).agg(aggregations)
    return result.rename(
        columns={"fixture_id": "n_fixtures", "was_home": "home_fixture_share"}
    ).sort_values(keys).reset_index(drop=True)


def clean_snapshot(snapshot_dir: Path, season: str) -> CleanedData:
    """Read one FPL raw snapshot, clean fixture histories, and aggregate gameweeks."""
    bootstrap = json.loads((snapshot_dir / "bootstrap-static.json").read_text(encoding="utf-8"))
    player_rows: dict[int, dict[str, Any]] = {}
    position_names = {
        position["id"]: position["singular_name_short"]
        for position in bootstrap["element_types"]
    }
    for player in bootstrap["elements"]:
        player_rows[int(player["id"])] = {
            **player,
            "position": position_names.get(player.get("element_type")),
        }
    team_names = {int(team["id"]): team["name"] for team in bootstrap["teams"]}
    fixture_data = json.loads((snapshot_dir / "fixtures.json").read_text(encoding="utf-8"))
    fixture_teams = {
        int(fixture["id"]): (int(fixture["team_h"]), int(fixture["team_a"]))
        for fixture in fixture_data
    }
    histories: list[Mapping[str, Any]] = []
    for history_path in sorted((snapshot_dir / "players").glob("*.json")):
        detail = json.loads(history_path.read_text(encoding="utf-8"))
        histories.extend(detail.get("history", []))
    cleaned, quality = clean_fixture_rows(
        histories, season, player_rows, team_names, fixture_teams=fixture_teams
    )
    gameweeks = aggregate_gameweeks(cleaned)
    quality.record(
        "rows_aggregated",
        len(cleaned) - len(gameweeks),
        "aggregated fixture-level rows to one observed player-gameweek row; blank gameweeks are not synthesized",
    )
    return CleanedData(cleaned, gameweeks, quality)


def write_parquet(data: CleanedData, output_dir: Path = PROCESSED_DIR) -> None:
    """Write fixture-level, aggregate, and quality-report Parquet/Markdown outputs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    data.fixtures.to_parquet(output_dir / "gameweek_fixtures.parquet", index=False)
    data.gameweeks.to_parquet(output_dir / "player_gameweeks.parquet", index=False)
    write_quality_report(data, ROOT / "docs" / "data_quality.md")


def write_quality_report(data: CleanedData, path: Path) -> None:
    """Write a concise auditable report of cleaning actions and known limitations."""
    out_of_range_prices = data.fixtures.loc[
        data.fixtures["price_out_of_range"], "price"
    ]
    affected_players = sorted(
        data.fixtures.loc[data.fixtures["price_out_of_range"], "player_name"]
        .dropna()
        .unique()
    )
    price_detail = ""
    if not out_of_range_prices.empty:
        player_list = ", ".join(affected_players[:10]) or "unknown player"
        price_detail = (
            f"- Observed price range: £{out_of_range_prices.min():.1f}–"
            f"£{out_of_range_prices.max():.1f}m ({player_list})."
        )
    lines = [
        "# Data quality report",
        "",
        "## Scope",
        "",
        f"- Input player-fixture rows: {data.report.input_rows:,}",
        f"- Clean fixture rows: {len(data.fixtures):,}",
        f"- Observed player-gameweek rows: {len(data.gameweeks):,}",
        f"- True duplicate fixture keys dropped: {data.report.counts.get('duplicate_fixture_rows', 0):,}",
        f"- Rows missing player/fixture/gameweek keys dropped: {data.report.counts.get('missing_key_rows', 0):,}",
        "- Distinct fixture rows in a double gameweek remain separate.",
        "- Range violations are retained and explicitly flagged; they are not silently discarded.",
        "- Prices are converted from FPL tenths to £m. Missing values are not imputed.",
        "- Zero-valued statistics are retained as observed; no missing statistic is replaced with zero.",
        "- Blank gameweeks are not synthesized because the available snapshot lacks historical player rosters.",
        "- The only available data is 2026–27 through GW 11; season drift and robust back-testing are unavailable.",
        "",
        "## Range validation",
        "",
        f"- Minutes outside 0–120: {data.report.counts.get('minutes_range_violations', 0):,}",
        f"- Prices outside £3.5–£15.5: {data.report.counts.get('price_range_violations', 0):,}",
        f"- Points outside -20–30: {data.report.counts.get('points_range_violations', 0):,}",
        price_detail,
        "- The observed high prices are retained because dropping them would also remove valid player-point outcomes; assess/revise the bound before model training.",
        "",
        "## Issues and actions",
        "",
    ]
    lines.extend(f"- {issue}" for issue in data.report.issues)
    if not data.report.issues:
        lines.append("- No data-quality issues were found by the recorded checks.")
    lines.extend(
        [
            "",
            "## PostgreSQL",
            "",
            "The reusable PostgreSQL writer targets the `src/db/schema.sql` tables. No database URL was available, so persistence was not run in this environment.",
            "For an existing database created from the earlier schema, apply [migration 001](../src/db/migrations/001_player_gameweek_stats.sql) once before writing; it converts stored tenths to £m and adds range flags and the aggregate table.",
            "",
            "## Reproduction",
            "",
            "From the repository root, run `python -m src.data.clean --snapshot data/raw/2026-11-27 --season 2026-27`. This writes `data/processed/gameweek_fixtures.parquet` and `data/processed/player_gameweeks.parquet`. Set `DATABASE_URL` locally to enable PostgreSQL upserts; do not put credentials in the repository.",
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def persist_to_postgres(data: CleanedData, database_url: str) -> None:
    """Upsert cleaned rows into tables defined in src/db/schema.sql."""
    fixture_columns = (
        "season", "element_id", "fixture_id", "gameweek", "opponent_team", "was_home",
        "minutes", "total_points", "goals_scored", "assists", "clean_sheets",
        "goals_conceded", "saves", "bonus", "bps", "influence", "creativity",
        "threat", "ict_index", "expected_goals", "expected_assists", "value",
        "minutes_out_of_range", "price_out_of_range", "points_out_of_range",
    )
    aggregate_columns = (
        "season", "element_id", "gameweek", "n_fixtures", "minutes", "total_points",
        "goals_scored", "assists", "clean_sheets", "goals_conceded", "saves", "bonus",
        "bps", "influence", "creativity", "threat", "ict_index", "expected_goals",
        "expected_assists", "price", "minutes_out_of_range", "price_out_of_range",
        "points_out_of_range",
    )
    fixture_frame = data.fixtures.copy()
    fixture_frame["value"] = fixture_frame["price"]
    fixture_rows = _records_for_database(fixture_frame, fixture_columns)
    aggregate_rows = _records_for_database(data.gameweeks, aggregate_columns)
    engine = create_database_engine(database_url)
    try:
        with engine.begin() as connection:
            _upsert_rows(
                connection,
                "gameweek_stats",
                fixture_columns,
                ("season", "element_id", "fixture_id"),
                fixture_rows,
            )
            _upsert_rows(
                connection,
                "player_gameweek_stats",
                aggregate_columns,
                ("season", "element_id", "gameweek"),
                aggregate_rows,
            )
    finally:
        engine.dispose()


def _records_for_database(frame: pd.DataFrame, columns: Sequence[str]) -> list[dict[str, Any]]:
    available = [column for column in columns if column in frame.columns]
    return [
        {column: _database_value(value) for column, value in row.items()}
        for row in frame[available].to_dict(orient="records")
    ]


def _database_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if hasattr(value, "item"):
        return value.item()
    return value


def _upsert_rows(
    connection: Any,
    table: str,
    columns: Sequence[str],
    keys: Sequence[str],
    rows: Sequence[Mapping[str, Any]],
) -> None:
    if not rows:
        return
    names = ", ".join(columns)
    parameters = ", ".join(f":{column}" for column in columns)
    updates = ", ".join(
        f"{column} = EXCLUDED.{column}" for column in columns if column not in keys
    )
    conflict = ", ".join(keys)
    statement = text(
        f"INSERT INTO {table} ({names}) VALUES ({parameters}) "
        f"ON CONFLICT ({conflict}) DO UPDATE SET {updates}"
    )
    connection.execute(statement, list(rows))


def main() -> None:
    """Clean the latest date-named raw snapshot and optionally persist to PostgreSQL."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="raw snapshot directory")
    parser.add_argument("--season", default="2026-27", help="season label, e.g. 2026-27")
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    args = parser.parse_args()
    candidates = (
        sorted(path for path in RAW_DIR.iterdir() if (path / "bootstrap-static.json").exists())
        if RAW_DIR.exists()
        else []
    )
    snapshot = args.snapshot or (candidates[-1] if candidates else None)
    if snapshot is None:
        parser.error(f"No snapshot containing bootstrap-static.json found under {RAW_DIR}")
    cleaned = clean_snapshot(snapshot, args.season)
    write_parquet(cleaned)
    if args.database_url:
        persist_to_postgres(cleaned, args.database_url)
    else:
        LOGGER.warning("DATABASE_URL is unset; PostgreSQL persistence was skipped")


if __name__ == "__main__":
    configure_logging()
    main()
