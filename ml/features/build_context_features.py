"""Step 5 of feature engineering: add FDR and lagged opponent strength features."""

from pathlib import Path
import numpy as np
import pandas as pd

IN_PATH = Path("data/processed/features_2023_24.csv")
FIXTURES_PATH = Path("data/raw/2023-24/fixtures.csv")
OUT_PATH = Path("data/processed/features_2023_24.csv")

df = pd.read_csv(IN_PATH, parse_dates=["kickoff_time"], low_memory=False)
fixtures = pd.read_csv(FIXTURES_PATH, low_memory=False)
fixtures["kickoff_time"] = pd.to_datetime(fixtures["kickoff_time"], utc=True, errors="coerce")

# 1. Fixture Difficulty Rating (FDR) for player's match
fdr_cols = fixtures[["id", "team_h_difficulty", "team_a_difficulty"]].rename(columns={"id": "fixture"})
df = df.drop(columns=["team_h_difficulty", "team_a_difficulty", "fdr", "opp_fdr"], errors="ignore")
df = df.merge(fdr_cols, on="fixture", how="left")
df["fdr"] = np.where(df["was_home"] == 1, df["team_h_difficulty"], df["team_a_difficulty"])
df["opp_fdr"] = np.where(df["was_home"] == 1, df["team_a_difficulty"], df["team_h_difficulty"])
df = df.drop(columns=["team_h_difficulty", "team_a_difficulty"])

# 2. Build team-match table from fixtures.csv for strictly lagged opponent strength
home_rows = fixtures[["id", "kickoff_time", "team_h", "team_h_score", "team_a_score"]].rename(
    columns={"id": "fixture", "team_h": "team_id", "team_h_score": "gf", "team_a_score": "ga"}
)
away_rows = fixtures[["id", "kickoff_time", "team_a", "team_a_score", "team_h_score"]].rename(
    columns={"id": "fixture", "team_a": "team_id", "team_a_score": "gf", "team_h_score": "ga"}
)
team_matches = pd.concat([home_rows, away_rows], ignore_index=True)

# Attach team-level xGC per (team_id, fixture) from player rows (max xGC of players on that team in that fixture)
# Using opponent_team + was_home from fixtures to map team_id cleanly
team_xgc = (
    df.assign(
        team_id=np.where(
            df["was_home"] == 1,
            df["fixture"].map(fixtures.set_index("id")["team_h"]),
            df["fixture"].map(fixtures.set_index("id")["team_a"]),
        )
    )
    .groupby(["team_id", "fixture"], as_index=False)["expected_goals_conceded"]
    .max()
    .rename(columns={"expected_goals_conceded": "team_xgc"})
)
team_matches = team_matches.merge(team_xgc, on=["team_id", "fixture"], how="left")
team_matches = team_matches.sort_values(["team_id", "kickoff_time", "fixture"]).reset_index(drop=True)

for src, out_col in (
    ("gf", "opp_goals_scored_mean_5"),
    ("ga", "opp_goals_conceded_mean_5"),
    ("team_xgc", "opp_xgc_mean_5"),
):
    shifted = team_matches.groupby("team_id")[src].shift(1)
    team_matches[out_col] = (
        shifted.groupby(team_matches["team_id"])
        .rolling(window=5, min_periods=1)
        .mean()
        .reset_index(level=0, drop=True)
    )

opp_features = team_matches[
    ["team_id", "fixture", "opp_goals_scored_mean_5", "opp_goals_conceded_mean_5", "opp_xgc_mean_5"]
].rename(columns={"team_id": "opponent_team"})

df = df.drop(
    columns=["opp_goals_scored_mean_5", "opp_goals_conceded_mean_5", "opp_xgc_mean_5"],
    errors="ignore",
)
df = df.merge(opp_features, on=["opponent_team", "fixture"], how="left")
df = df.sort_values(["player_code", "kickoff_time", "fixture"]).reset_index(drop=True)

# 3. Leakage check on 100 random rows with opponent history
sample = df[df["opp_goals_conceded_mean_5"].notna()].sample(n=100, random_state=42)
for _, row in sample.iterrows():
    opp_hist = team_matches[
        (team_matches["team_id"] == row["opponent_team"])
        & (team_matches["kickoff_time"] < row["kickoff_time"])
    ].tail(5)
    assert np.isclose(row["opp_goals_conceded_mean_5"], opp_hist["ga"].mean()), "Opponent leakage mismatch"
print("Opponent context leakage test passed")

print("\nCorrelation with total_points:")
for col in ("fdr", "opp_fdr", "opp_goals_scored_mean_5", "opp_goals_conceded_mean_5", "opp_xgc_mean_5"):
    print(f"  {col}: {df[col].corr(df['total_points']):.4f}")

df.to_csv(OUT_PATH, index=False)
print(f"\nSaved {df.shape} to {OUT_PATH}")
