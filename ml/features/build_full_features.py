"""Step 4 of feature engineering: add lagged rolling underlying & ICT features."""

from pathlib import Path
import numpy as np
import pandas as pd

IN_PATH = Path("data/processed/rolling_form_2023_24.csv")
OUT_PATH = Path("data/processed/features_2023_24.csv")

STAT_PREFIXES = {
    "minutes": "minutes",
    "expected_goals": "xg",
    "expected_assists": "xa",
    "expected_goal_involvements": "xgi",
    "ict_index": "ict",
    "bps": "bps",
}

df = pd.read_csv(IN_PATH, parse_dates=["kickoff_time"], low_memory=False)
df = df.sort_values(["player_code", "kickoff_time", "fixture"]).reset_index(drop=True)

new_cols: list[str] = []
for src_col, prefix in STAT_PREFIXES.items():
    shifted = df.groupby("player_code")[src_col].shift(1)
    for w in (3, 5):
        col_name = f"{prefix}_mean_{w}"
        df[col_name] = (
            shifted.groupby(df["player_code"])
            .rolling(window=w, min_periods=1)
            .mean()
            .reset_index(level=0, drop=True)
        )
        new_cols.append(col_name)

# Leakage test on 200 random rows with history_len >= 5
eligible = df[df["history_len"] >= 5].sample(n=200, random_state=42)
for idx, row in eligible.iterrows():
    p_rows = df[(df["player_code"] == row["player_code"]) & (df.index < idx)]
    assert np.isclose(row["minutes_mean_5"], p_rows["minutes"].tail(5).mean()), f"Minutes mismatch at {idx}"
    assert np.isclose(row["xg_mean_5"], p_rows["expected_goals"].tail(5).mean()), f"xG mismatch at {idx}"
print("Leakage test passed")

print("\nCorrelation with total_points:")
for col in new_cols:
    print(f"  {col}: {df[col].corr(df['total_points']):.4f}")

df.to_csv(OUT_PATH, index=False)
print(f"\nSaved {df.shape} to {OUT_PATH}")
