"""Baseline next-gameweek point predictors (benchmarks for later ML models)."""

import os
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

VAL_SEASON, TEST_SEASON = "2025-26", "2026-27"
OUT_PATH = Path("reports/baseline_metrics.csv")

QUERY = """
SELECT g.season, g.gameweek, ps.code AS player_code, ps.position,
       SUM(g.total_points) AS total_points, SUM(g.minutes) AS minutes,
       COUNT(*) AS n_fixtures
FROM gameweek_stats g
JOIN player_seasons ps USING (season, element_id)
WHERE ps.position IN ('GKP', 'DEF', 'MID', 'FWD')
GROUP BY g.season, g.gameweek, ps.code, ps.position
"""

MODELS = ["zero", "position_mean", "rolling_1", "rolling_3",
          "rolling_5", "rolling_10", "season_avg"]


def load_data() -> pd.DataFrame:
    load_dotenv()
    return pd.read_sql(QUERY, create_engine(os.environ["DATABASE_URL"]))


def add_predictions(df: pd.DataFrame) -> pd.DataFrame:
    """One row per player-gameweek. Every feature uses earlier gameweeks only."""
    df = df.sort_values(["player_code", "season", "gameweek"]).reset_index(drop=True)
    past = df.groupby("player_code")["total_points"].shift(1)

    for w in (1, 3, 5, 10):
        df[f"rolling_{w}"] = past.groupby(df["player_code"]).transform(
            lambda s: s.rolling(w, min_periods=1).mean()
        )
    df["season_avg"] = df.groupby(["player_code", "season"])["total_points"].transform(
        lambda s: s.shift(1).expanding().mean()
    )
    df["recent_minutes"] = (
        df.groupby("player_code")["minutes"].shift(1)
        .groupby(df["player_code"])
        .transform(lambda s: s.rolling(3, min_periods=1).sum())
    )
    return df


def evaluate(df: pd.DataFrame, season: str) -> pd.DataFrame:
    history = df[df["season"] < season]
    test = df[df["season"] == season].copy()
    if history.empty or test.empty:
        raise ValueError(f"Need data for {season} and at least one earlier season")

    # Fallback for players with no history, learnt from earlier seasons only
    test["position_mean"] = test["position"].map(
        history.groupby("position")["total_points"].mean()
    )
    test["zero"] = 0.0

    rows = []
    subsets = {"all": test, "recently_played": test[test["recent_minutes"] > 0]}
    for subset, data in subsets.items():
        for model in MODELS:
            pred = data[model].fillna(data["position_mean"])
            error = data["total_points"] - pred

            # Ranking quality within each gameweek (undefined for constant preds)
            spearman = np.nan
            if pred.nunique() > 1:
                ranks = data.assign(pred=pred).groupby("gameweek")[
                    ["pred", "total_points"]].rank()
                spearman = ranks.groupby(data["gameweek"]).apply(
                    lambda g: g["pred"].corr(g["total_points"])
                ).mean()

            rows.append({
                "season": season, "subset": subset, "model": model, "n": len(data),
                "mae": error.abs().mean(),
                "rmse": np.sqrt((error ** 2).mean()),
                "spearman": spearman,
            })
    return pd.DataFrame(rows)


def main() -> None:
    df = add_predictions(load_data())
    results = pd.concat([evaluate(df, VAL_SEASON), evaluate(df, TEST_SEASON)])
    OUT_PATH.parent.mkdir(exist_ok=True)
    results.to_csv(OUT_PATH, index=False)
    print(results.to_string(index=False, float_format="%.3f"))


if __name__ == "__main__":
    main()