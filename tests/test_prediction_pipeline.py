"""Leakage regression test for prediction features."""

import pandas as pd

from ml.prediction.data_loading import load_seasons
from ml.prediction.features import build_features


def _write_season(root, points) -> None:
    season = root / "2024-25"
    (season / "gws").mkdir(parents=True)
    pd.DataFrame(
        [
            {"id": 11, "code": 111, "element_type": 3, "team": 1},
            {"id": 22, "code": 222, "element_type": 2, "team": 2},
        ]
    ).to_csv(season / "players_raw.csv", index=False)
    rows = []
    fixtures = []
    for round_number, score in enumerate(points, start=1):
        fixture_id = round_number
        fixtures.append(
            {
                "id": fixture_id,
                "event": round_number,
                "kickoff_time": f"2024-08-{10 + round_number:02d}T14:00:00Z",
                "team_h": 1,
                "team_a": 2,
            }
        )
        for player, opposing, team, is_home, value in (
            (11, 2, 1, True, score),
            (22, 1, 2, False, 2),
        ):
            rows.append(
                {
                    "element": player,
                    "name": f"Player {player}",
                    "position": "MID" if player == 11 else "DEF",
                    "round": round_number,
                    "fixture": fixture_id,
                    "kickoff_time": fixtures[-1]["kickoff_time"],
                    "opponent_team": opposing,
                    "was_home": is_home,
                    "value": 50,
                    "minutes": 90,
                    "starts": 1,
                    "total_points": value,
                    "expected_goals": 0.4,
                    "expected_goal_involvements": 0.5,
                    "expected_goals_conceded": 0.3,
                    "ict_index": 5,
                    "bps": 10,
                }
            )
    pd.DataFrame(rows).to_csv(season / "gws" / "merged_gw.csv", index=False)
    pd.DataFrame(fixtures).to_csv(season / "fixtures.csv", index=False)


def test_gameweek_features_exclude_current_and_future_results(tmp_path) -> None:
    original_root = tmp_path / "original"
    changed_root = tmp_path / "changed"
    _write_season(original_root, [3, 7, 9])
    _write_season(changed_root, [3, 99, -10])

    original = build_features(load_seasons(original_root, ("2024-25",)))
    changed = build_features(load_seasons(changed_root, ("2024-25",)))
    player_original = original[original["player_code"].eq("111")].sort_values("round")
    player_changed = changed[changed["player_code"].eq("111")].sort_values("round")

    assert player_original.iloc[1]["points_mean_3"] == 3
    pd.testing.assert_series_equal(
        player_original.iloc[:2]["points_mean_3"].reset_index(drop=True),
        player_changed.iloc[:2]["points_mean_3"].reset_index(drop=True),
    )


def test_postponed_prior_round_is_not_available_before_its_kickoff(tmp_path) -> None:
    root = tmp_path / "postponed"
    _write_season(root, [3, 7, 9])
    gameweek_path = root / "2024-25" / "gws" / "merged_gw.csv"
    fixtures_path = root / "2024-25" / "fixtures.csv"
    gameweeks = pd.read_csv(gameweek_path)
    fixtures = pd.read_csv(fixtures_path)
    delayed_time = "2024-12-01T14:00:00Z"
    gameweeks.loc[gameweeks["round"].eq(1), "kickoff_time"] = delayed_time
    fixtures.loc[fixtures["event"].eq(1), "kickoff_time"] = delayed_time
    gameweeks.to_csv(gameweek_path, index=False)
    fixtures.to_csv(fixtures_path, index=False)

    features = build_features(load_seasons(root, ("2024-25",)))
    round_two = features[
        features["player_code"].eq("111") & features["round"].eq(2)
    ].iloc[0]

    assert pd.isna(round_two["points_mean_3"])


def test_double_gameweek_is_one_player_row(tmp_path) -> None:
    root = tmp_path / "double"
    _write_season(root, [3, 7, 9])
    gameweek_path = root / "2024-25" / "gws" / "merged_gw.csv"
    rows = pd.read_csv(gameweek_path)
    second_fixture = rows[(rows["element"] == 11) & (rows["round"] == 2)].iloc[0].copy()
    second_fixture["fixture"] = 20
    second_fixture["total_points"] = 4
    rows = pd.concat([rows, second_fixture.to_frame().T], ignore_index=True)
    rows.to_csv(gameweek_path, index=False)

    features = build_features(load_seasons(root, ("2024-25",)))
    player = features[
        features["player_code"].eq("111") & features["round"].eq(2)
    ]

    assert len(player) == 1
    assert player.iloc[0]["fixture_count"] == 2
    assert player.iloc[0]["total_points"] == 11


def test_fixture_teams_override_current_player_team(tmp_path) -> None:
    root = tmp_path / "transferred"
    _write_season(root, [3, 7, 9])
    players_path = root / "2024-25" / "players_raw.csv"
    players = pd.read_csv(players_path)
    players.loc[players["code"].eq(111), "team"] = 99
    players.to_csv(players_path, index=False)

    season = load_seasons(root, ("2024-25",))[0]
    player_rows = season.gameweeks[season.gameweeks["player_code"].eq("111")]

    assert player_rows["team_id"].eq(1).all()
