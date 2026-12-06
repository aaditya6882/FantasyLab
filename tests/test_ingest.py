from decimal import Decimal

from sqlalchemy import Column, Integer, MetaData, Table, Text, create_engine, select, func

from src.data.ingest import _upsert, convert_price, normalise_gameweek_stat


def test_convert_price_from_tenths() -> None:
    assert convert_price(55) == Decimal("5.5")
    assert convert_price("105") == Decimal("10.5")


def test_convert_price_keeps_missing_values_missing() -> None:
    assert convert_price(None) is None
    assert convert_price("") is None
    assert convert_price("nan") is None


def test_missing_gameweek_values_become_none() -> None:
    stat = normalise_gameweek_stat(
        {
            "element": "12",
            "round": "3",
            "fixture": "",
            "minutes": "-",
            "total_points": "4",
            "value": "",
            "was_home": "False",
            "expected_goals": "nan",
        },
        "2024-25",
    )

    assert stat["player_id"] == 12
    assert stat["gameweek"] == 3
    assert stat["fixture_id"] is None
    assert stat["minutes"] is None
    assert stat["value"] is None
    assert stat["expected_goals"] is None
    assert stat["was_home"] is False


def test_upsert_is_idempotent_and_updates_existing_row() -> None:
    metadata = MetaData()
    example = Table(
        "example",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("name", Text),
    )
    engine = create_engine("sqlite:///:memory:")
    try:
        metadata.create_all(engine)
        with engine.begin() as connection:
            assert _upsert(connection, example, [{"id": 1, "name": "first"}]) == 1
            assert _upsert(connection, example, [{"id": 1, "name": "updated"}]) == 1
            assert connection.scalar(select(func.count()).select_from(example)) == 1
            assert connection.scalar(select(example.c.name)) == "updated"
    finally:
        engine.dispose()
