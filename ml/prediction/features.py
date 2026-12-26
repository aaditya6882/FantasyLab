"""Build gameweek-level predictors using only pre-gameweek information."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.prediction.data_loading import SeasonData

ROLLING_STATS = {
    "total_points": "points",
    "minutes": "minutes",
    "starts": "starts",
    "expected_goal_involvements": "xgi",
    "expected_goals_conceded": "xgc",
    "ict_index": "ict",
    "bps": "bps",
}
WINDOWS = (3, 5, 10)


def _team_strength(rows: pd.DataFrame) -> pd.DataFrame:
    """Look up opponents' last five completed fixtures before each deadline."""
    team_fixtures = (
        rows.groupby(["team_id", "round", "fixture"], as_index=False)
        .agg(
            team_xg=("expected_goals", lambda values: values.sum(min_count=1)),
            team_xgc=("expected_goals_conceded", "mean"),
            available_at=("kickoff_time", "max"),
        )
        .sort_values(["team_id", "available_at", "fixture"])
    )
    targets = rows[["round", "opponent_team", "gameweek_deadline"]].drop_duplicates()
    strength_rows = []
    for target in targets.itertuples(index=False):
        history = team_fixtures[
            team_fixtures["team_id"].eq(target.opponent_team)
            & team_fixtures["available_at"].lt(target.gameweek_deadline)
        ].tail(5)
        strength_rows.append(
            {
                "round": target.round,
                "opponent_team": target.opponent_team,
                "opp_xg_mean_5": history["team_xg"].mean(),
                "opp_xgc_mean_5": history["team_xgc"].mean(),
            }
        )
    return pd.DataFrame(
        strength_rows,
        columns=["round", "opponent_team", "opp_xg_mean_5", "opp_xgc_mean_5"],
    )


def _season_gameweeks(data: SeasonData) -> pd.DataFrame:
    rows = data.gameweeks.copy()
    rows = rows.sort_values(["kickoff_time", "fixture"])
    rows = rows.drop_duplicates(["player_code", "round", "fixture"], keep="first")

    strength = _team_strength(rows)
    rows = rows.merge(
        strength,
        on=["opponent_team", "round"],
        how="left",
        validate="many_to_one",
    )
    group = rows.groupby(["season", "player_code", "round"], sort=False, dropna=False)
    result = group.agg(
        name=("name", "first") if "name" in rows else ("player_code", "first"),
        position=("position", "first"),
        kickoff_time=("kickoff_time", "min"),
        gameweek_deadline=("gameweek_deadline", "first"),
        available_at=("kickoff_time", "max"),
        price=("price", "first"),
        fixture_count=("fixture", "nunique"),
        home_fixtures=("was_home", "sum"),
        opp_xg_mean_5=("opp_xg_mean_5", "mean"),
        opp_xgc_mean_5=("opp_xgc_mean_5", "mean"),
    ).reset_index()
    result["away_fixtures"] = result["fixture_count"] - result["home_fixtures"]
    result["home_share"] = result["home_fixtures"] / result["fixture_count"].clip(lower=1)

    for column in ROLLING_STATS:
        result[column] = group[column].sum(min_count=1).to_numpy()
    return result


def build_features(seasons: list[SeasonData]) -> pd.DataFrame:
    """Aggregate double gameweeks and add lagged player form across seasons."""
    if not seasons:
        raise ValueError("At least one season is required")
    data = pd.concat([_season_gameweeks(season) for season in seasons], ignore_index=True)
    data = data.sort_values(["season", "round", "player_code"]).reset_index(drop=True)

    feature_values = {
        f"{prefix}_mean_{window}": np.full(len(data), np.nan)
        for prefix in ROLLING_STATS.values()
        for window in WINDOWS
    }
    for _, player_rows in data.groupby("player_code", sort=False):
        player_rows = player_rows.sort_values(["season", "round"])
        for position, (row_index, row) in enumerate(player_rows.iterrows()):
            prior = player_rows.iloc[:position]
            prior = prior[prior["available_at"] < row["gameweek_deadline"]]
            for source, prefix in ROLLING_STATS.items():
                history = prior[source]
                for window in WINDOWS:
                    feature_values[f"{prefix}_mean_{window}"][row_index] = (
                        history.tail(window).mean()
                    )
    for column, values in feature_values.items():
        data[column] = values
    return data


def model_matrix(data: pd.DataFrame) -> pd.DataFrame:
    """Select numeric predictors and create stable position indicator columns."""
    rolling = [
        f"{prefix}_mean_{window}"
        for prefix in ROLLING_STATS.values()
        for window in WINDOWS
    ]
    numeric = [
        "price", "round", "fixture_count", "home_fixtures",
        "away_fixtures", "home_share", "opp_xg_mean_5", "opp_xgc_mean_5",
        *rolling,
    ]
    matrix = data[numeric].apply(pd.to_numeric, errors="coerce")
    position = data["position"].replace({"GKP": "GK"}).fillna("UNK")
    for value in ("GK", "DEF", "MID", "FWD", "UNK"):
        matrix[f"position_{value}"] = position.eq(value).astype(float)
    return matrix
