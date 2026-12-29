"""Unit tests for historical FPL data collection and harmonisation."""

from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from src.data.collection.collect import (
    harmonise_merged_gw,
    parse_season_folders,
    read_csv_with_fallback,
    upsert_season_to_db,
)


def test_parse_season_folders() -> None:
    payload = [
        {"type": "dir", "name": "2015-16"},
        {"type": "dir", "name": "2016-17"},
        {"type": "dir", "name": "2022-23"},
        {"type": "file", "name": "README.md"},
        {"type": "dir", "name": "other_folder"},
    ]
    assert parse_season_folders(payload) == ["2016-17", "2022-23"]


def test_read_csv_with_fallback_latin1(tmp_path: Path) -> None:
    csv_path = tmp_path / "latin1.csv"
    csv_path.write_bytes("name,points\nJosé,10\n".encode("latin-1"))

    df = read_csv_with_fallback(csv_path, season="2022-23")
    assert df.loc[0, "name"] == "José"
    assert df.loc[0, "season"] == "2022-23"


def test_harmonise_merged_gw_missing_cols_are_nan_and_dgw_flagged() -> None:
    gw_df = pd.DataFrame(
        [
            {"element": 1, "fixture": 10, "round": 1, "minutes": 90, "total_points": 6, "team": 1},
            {"element": 1, "fixture": 11, "round": 1, "minutes": 60, "total_points": 2, "team": 1},
            {"element": 2, "fixture": 10, "round": 1, "minutes": 90, "total_points": 1, "team": 2},
        ]
    )
    players_raw = pd.DataFrame(
        [
            {"id": 1, "code": 1001, "web_name": "Salah"},
        ]
    )
    teams_df = pd.DataFrame(
        [
            {"id": 1, "name": "Liverpool", "short_name": "LIV"},
            {"id": 2, "name": "Arsenal", "short_name": "ARS"},
        ]
    )

    harmonised, unmatched = harmonise_merged_gw(gw_df, "2018-19", players_raw, teams_df)

    # Missing xG column must be NaN, never 0
    assert harmonised["expected_goals"].isna().all()
    # DGW flagged for element 1 (2 rows in round 1), False for element 2
    assert harmonised.loc[harmonised["element"] == 1, "is_dgw"].all()
    assert not harmonised.loc[harmonised["element"] == 2, "is_dgw"].any()
    # Player 2 is unmatched in players_raw
    assert unmatched == 1
    assert harmonised.loc[harmonised["element"] == 1, "team_name"].iloc[0] == "Liverpool"


def test_upsert_season_to_db_idempotent_dedup() -> None:
    mock_conn = MagicMock()
    mock_engine = MagicMock()
    mock_engine.begin.return_value.__enter__.return_value = mock_conn

    gw_df = pd.DataFrame(
        [
            {"element": 1, "fixture": 10, "round": 1, "player_code": 1001, "minutes": 90, "total_points": 6, "is_dgw": False},
            {"element": 1, "fixture": 10, "round": 1, "player_code": 1001, "minutes": 90, "total_points": 6, "is_dgw": False},
        ]
    )
    players_raw = pd.DataFrame([{"id": 1, "code": 1001, "web_name": "Salah", "team": 1, "element_type": 3, "now_cost": 125}])
    teams_df = pd.DataFrame([{"id": 1, "name": "Liverpool", "short_name": "LIV", "strength": 5}])

    upsert_season_to_db(mock_engine, "2022-23", gw_df, players_raw, teams_df, None)

    # Verify gameweek_stats upsert received deduplicated 1 row (not 2)
    last_call_args = mock_conn.execute.call_args_list[-1]
    inserted_rows = last_call_args[0][1]
    assert len(inserted_rows) == 1
    assert inserted_rows[0]["player_code"] == 1001
