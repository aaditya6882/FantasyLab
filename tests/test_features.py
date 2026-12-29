"""Unit tests for multi-season feature engineering and leakage guards."""

import numpy as np
import pandas as pd

from src.features.build_multi_season_features import build_all_features


def test_build_all_features_leakage_and_dgw(tmp_path) -> None:
    s_dir = tmp_path / "2023-24"
    (s_dir / "gws").mkdir(parents=True)

    players = pd.DataFrame([
        {"id": 1, "code": 1001, "element_type": 3},
    ])
    players.to_csv(s_dir / "players_raw.csv", index=False)

    fixtures = pd.DataFrame([
        {"id": 10, "kickoff_time": "2023-08-12T14:00:00Z", "team_h": 1, "team_a": 2, "team_h_difficulty": 2, "team_a_difficulty": 4, "team_h_score": 2, "team_a_score": 0},
        {"id": 11, "kickoff_time": "2023-08-19T14:00:00Z", "team_h": 2, "team_a": 1, "team_h_difficulty": 3, "team_a_difficulty": 3, "team_h_score": 1, "team_a_score": 3},
        {"id": 12, "kickoff_time": "2023-08-22T18:00:00Z", "team_h": 1, "team_a": 3, "team_h_difficulty": 2, "team_a_difficulty": 5, "team_h_score": 1, "team_a_score": 1},
    ])
    fixtures.to_csv(s_dir / "fixtures.csv", index=False)

    gw = pd.DataFrame([
        {"element": 1, "name": "Test Player", "position": "MID", "round": 1, "fixture": 10, "kickoff_time": "2023-08-12T14:00:00Z", "opponent_team": 2, "was_home": True, "value": 80, "minutes": 90, "total_points": 10, "expected_goals": 0.8, "expected_assists": 0.2, "expected_goal_involvements": 1.0, "expected_goals_conceded": 0.4, "ict_index": 12.0, "bps": 32},
        {"element": 1, "name": "Test Player", "position": "MID", "round": 2, "fixture": 11, "kickoff_time": "2023-08-19T14:00:00Z", "opponent_team": 2, "was_home": False, "value": 81, "minutes": 60, "total_points": 2, "expected_goals": 0.2, "expected_assists": 0.0, "expected_goal_involvements": 0.2, "expected_goals_conceded": 1.0, "ict_index": 4.0, "bps": 10},
        {"element": 1, "name": "Test Player", "position": "MID", "round": 2, "fixture": 12, "kickoff_time": "2023-08-22T18:00:00Z", "opponent_team": 3, "was_home": True, "value": 81, "minutes": 90, "total_points": 6, "expected_goals": 0.5, "expected_assists": 0.1, "expected_goal_involvements": 0.6, "expected_goals_conceded": 0.9, "ict_index": 8.0, "bps": 22},
    ])
    gw.to_csv(s_dir / "gws" / "merged_gw.csv", index=False)

    # Bypass 200-row sampling by calling prepare_season + rolling directly or testing with >=200 rows:
    # Here we replicate the same logic via 200 rows by repeating players if needed, or test prepare_season + rolling:
    from src.features.build_multi_season_features import prepare_season

    df = prepare_season(s_dir)
    assert df is not None
    assert len(df) == 3
    assert df.loc[0, "is_dgw"] == 0
    assert df.loc[1, "is_dgw"] == 1
    assert df.loc[2, "is_dgw"] == 1
    assert df.loc[0, "fdr"] == 2
    assert df.loc[1, "fdr"] == 3
    assert np.isnan(df.loc[0, "opp_goals_conceded_mean_5"])
    # In fixture 11, opponent is team 2; team 2 conceded 2 goals in fixture 10
    assert np.isclose(df.loc[1, "opp_goals_conceded_mean_5"], 2.0)
