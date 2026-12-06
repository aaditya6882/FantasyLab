from __future__ import annotations

import pandas as pd
from sqlalchemy import (
    Boolean,
    Column,
    Integer,
    MetaData,
    Numeric,
    PrimaryKeyConstraint,
    Table,
    Text,
    create_engine,
    select,
)

from src.data.clean import (
    CleanedData,
    QualityReport,
    aggregate_gameweeks,
    clean_fixture_rows,
    persist_to_postgres,
    standardize_name,
    standardize_position,
)


PLAYERS = {
    7: {
        "web_name": "  Alex   Example ",
        "first_name": "Alex",
        "second_name": "Example",
        "team": 1,
        "position": "GKP",
    }
}
TEAMS = {1: " Arsenal "}


def row(fixture_id: int, points: int | None = 5, **overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "element": 7,
        "fixture": fixture_id,
        "round": 4,
        "kickoff_time": "2026-09-01T12:00:00Z",
        "was_home": "True",
        "minutes": 90,
        "total_points": points,
        "value": 55,
        "goals_scored": 0,
        "expected_goals": "0.12",
    }
    values.update(overrides)
    return values


def test_normalizes_names_positions_and_tenths_price() -> None:
    cleaned, _ = clean_fixture_rows([row(10)], "2026-27", PLAYERS, TEAMS)

    assert cleaned.loc[0, "player_name"] == "Alex Example"
    assert cleaned.loc[0, "team_name"] == "Arsenal"
    assert cleaned.loc[0, "position"] == "GK"
    assert cleaned.loc[0, "price"] == 5.5
    assert str(cleaned.loc[0, "kickoff_time"].tz) == "UTC"
    assert bool(cleaned.loc[0, "was_home"])
    assert standardize_name("  Jos\u00e9   Silva ") == "Jos\u00e9 Silva"
    assert standardize_position("GKP") == "GK"


def test_persisted_gameweek_value_is_converted_to_millions(tmp_path) -> None:
    history = row(
        10,
        value=156,
        opponent_team=2,
        assists=0,
        clean_sheets=0,
        goals_conceded=0,
        saves=0,
        bonus=0,
        bps=0,
        influence=0,
        creativity=0,
        threat=0,
        ict_index=0,
        expected_assists=0,
    )
    cleaned, report = clean_fixture_rows([history], "2026-27", PLAYERS, TEAMS)
    database_path = tmp_path / "fantasylab.sqlite"
    metadata = MetaData()
    gameweek_stats = Table(
        "gameweek_stats",
        metadata,
        Column("season", Text, nullable=False),
        Column("element_id", Integer, nullable=False),
        Column("fixture_id", Integer, nullable=False),
        Column("gameweek", Integer, nullable=False),
        Column("opponent_team", Integer),
        Column("was_home", Boolean),
        Column("minutes", Integer),
        Column("total_points", Integer),
        Column("goals_scored", Integer),
        Column("assists", Integer),
        Column("clean_sheets", Integer),
        Column("goals_conceded", Integer),
        Column("saves", Integer),
        Column("bonus", Integer),
        Column("bps", Integer),
        Column("influence", Numeric),
        Column("creativity", Numeric),
        Column("threat", Numeric),
        Column("ict_index", Numeric),
        Column("expected_goals", Numeric),
        Column("expected_assists", Numeric),
        Column("value", Numeric(4, 2)),
        Column("minutes_out_of_range", Boolean, nullable=False),
        Column("price_out_of_range", Boolean, nullable=False),
        Column("points_out_of_range", Boolean, nullable=False),
        PrimaryKeyConstraint("season", "element_id", "fixture_id"),
    )
    engine = create_engine(f"sqlite:///{database_path}")
    try:
        metadata.create_all(engine)
    finally:
        engine.dispose()

    persist_to_postgres(
        CleanedData(cleaned, pd.DataFrame(), report),
        f"sqlite:///{database_path}",
    )

    engine = create_engine(f"sqlite:///{database_path}")
    try:
        with engine.connect() as connection:
            persisted_price = connection.scalar(select(gameweek_stats.c.value))
    finally:
        engine.dispose()
    assert float(persisted_price) == 15.6


def test_uses_fixture_sides_for_player_team_at_that_match() -> None:
    cleaned, _ = clean_fixture_rows(
        [row(10)],
        "2026-27",
        PLAYERS,
        {1: "Arsenal", 2: "Chelsea"},
        fixture_teams={10: (2, 1)},
    )

    assert cleaned.loc[0, "team_id"] == 2
    assert cleaned.loc[0, "team_name"] == "Chelsea"


def test_deduplicates_same_fixture_but_preserves_double_gameweek() -> None:
    cleaned, report = clean_fixture_rows(
        [row(10), row(10, points=9), row(11, points=3)], "2026-27", PLAYERS, TEAMS
    )
    aggregate = aggregate_gameweeks(cleaned)

    assert len(cleaned) == 2
    assert report.counts["duplicate_fixture_rows"] == 1
    assert len(aggregate) == 1
    assert aggregate.loc[0, "n_fixtures"] == 2
    assert aggregate.loc[0, "total_points"] == 8
    assert aggregate.loc[0, "minutes"] == 180


def test_aggregation_does_not_turn_all_missing_stats_into_zero() -> None:
    cleaned, _ = clean_fixture_rows(
        [row(10, points=None, minutes=None, expected_goals="-")],
        "2026-27",
        PLAYERS,
        TEAMS,
    )
    aggregate = aggregate_gameweeks(cleaned)

    assert pd.isna(aggregate.loc[0, "total_points"])
    assert pd.isna(aggregate.loc[0, "minutes"])
    assert pd.isna(aggregate.loc[0, "expected_goals"])
    assert aggregate.loc[0, "goals_scored"] == 0


def test_invalid_ranges_are_flagged_and_missing_values_not_imputed() -> None:
    cleaned, report = clean_fixture_rows(
        [
            row(10, minutes=121),
            row(11, value=20),
            row(12, total_points=-21),
            row(13, minutes=None, value=None, expected_goals="-"),
        ],
        "2026-27",
        PLAYERS,
        TEAMS,
    )

    assert len(cleaned) == 4
    assert report.counts["minutes_range_violations"] == 1
    assert report.counts["price_range_violations"] == 1
    assert report.counts["points_range_violations"] == 1
    missing = cleaned.loc[cleaned.fixture_id == 13].iloc[0]
    assert pd.isna(missing.minutes)
    assert pd.isna(missing.price)
    assert pd.isna(missing.expected_goals)
    assert not bool(missing.price_out_of_range)


def test_missing_required_key_is_dropped() -> None:
    cleaned, report = clean_fixture_rows(
        [row(10), row(11, fixture=None)], "2026-27", PLAYERS, TEAMS
    )

    assert len(cleaned) == 1
    assert report.counts["missing_key_rows"] == 1
