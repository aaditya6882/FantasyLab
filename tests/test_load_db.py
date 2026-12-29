import json

from sqlalchemy import (
    Column,
    ForeignKeyConstraint,
    Integer,
    MetaData,
    PrimaryKeyConstraint,
    Table,
    Text,
    create_engine,
    func,
    select,
)

from src.data.load import load_snapshot


def test_load_snapshot_twice_keeps_database_row_counts_unchanged(tmp_path) -> None:
    snapshot_dir = tmp_path / "2026-11-30"
    snapshot_dir.mkdir()
    (snapshot_dir / "bootstrap-static.json").write_text(
        json.dumps(
            {
                "teams": [
                    {"id": 1, "name": "Arsenal", "short_name": "ARS", "strength": 4}
                ],
                "element_types": [{"id": 3, "singular_name_short": "MID"}],
                "elements": [
                    {
                        "id": 7,
                        "code": 700,
                        "first_name": "Alex",
                        "second_name": "Example",
                        "web_name": "Example",
                        "team": 1,
                        "element_type": 3,
                        "now_cost": 55,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (snapshot_dir / "fixtures.json").write_text(
        json.dumps(
            [
                {
                    "id": 10,
                    "event": 4,
                    "team_h": 1,
                    "team_a": 2,
                    "team_h_difficulty": 2,
                    "team_a_difficulty": 3,
                    "home_score": None,
                    "away_score": None,
                    "kickoff_time": None,
                    "finished": False,
                }
            ]
        ),
        encoding="utf-8",
    )

    metadata = MetaData()
    teams = Table(
        "teams",
        metadata,
        Column("season", Text, nullable=False),
        Column("id", Integer, nullable=False),
        Column("name", Text, nullable=False),
        Column("short_name", Text, nullable=False),
        Column("strength", Integer),
        PrimaryKeyConstraint("season", "id"),
    )
    players = Table(
        "players",
        metadata,
        Column("code", Integer, primary_key=True),
        Column("first_name", Text),
        Column("second_name", Text),
        Column("web_name", Text, nullable=False),
    )
    player_seasons = Table(
        "player_seasons",
        metadata,
        Column("season", Text, nullable=False),
        Column("element_id", Integer, nullable=False),
        Column("code", Integer, nullable=False),
        Column("team_id", Integer, nullable=False),
        Column("position", Text, nullable=False),
        Column("now_cost", Integer, nullable=False),
        PrimaryKeyConstraint("season", "element_id"),
        ForeignKeyConstraint(["code"], ["players.code"]),
        ForeignKeyConstraint(["season", "team_id"], ["teams.season", "teams.id"]),
    )
    fixtures = Table(
        "fixtures",
        metadata,
        Column("season", Text, nullable=False),
        Column("id", Integer, nullable=False),
        Column("gameweek", Integer),
        Column("home_team_id", Integer, nullable=False),
        Column("away_team_id", Integer, nullable=False),
        Column("home_difficulty", Integer),
        Column("away_difficulty", Integer),
        Column("home_score", Integer),
        Column("away_score", Integer),
        Column("kickoff_time", Text),
        Column("finished", Integer),
        PrimaryKeyConstraint("season", "id"),
    )

    engine = create_engine("sqlite:///:memory:")
    try:
        metadata.create_all(engine)
        first_counts = load_snapshot(engine, snapshot_dir, "2026-27")
        second_counts = load_snapshot(engine, snapshot_dir, "2026-27")

        with engine.connect() as connection:
            row_counts = {
                table.name: connection.scalar(select(func.count()).select_from(table))
                for table in (teams, players, player_seasons, fixtures)
            }
    finally:
        engine.dispose()

    expected_counts = {"teams": 1, "players": 1, "player_seasons": 1, "fixtures": 1}
    assert first_counts == expected_counts
    assert second_counts == expected_counts
    assert row_counts == expected_counts
