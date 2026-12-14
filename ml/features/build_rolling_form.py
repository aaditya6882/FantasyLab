"""Build lagged rolling form features for total_points from prepared 2023-24 data."""

from pathlib import Path
import numpy as np
import pandas as pd

IN_PATH = Path("data/processed/prepared_2023_24.csv")
OUT_PATH = Path("data/processed/rolling_form_2023_24.csv")

df = pd.read_csv(IN_PATH, parse_dates=["kickoff_time"], low_memory=False)
df = df.sort_values(["player_code", "kickoff_time", "fixture"]).reset_index(drop=True)

shifted_pts = df.groupby("player_code")["total_points"].shift(1)

for w in (3, 5, 10):
    df[f"points_mean_{w}"] = (
        shifted_pts.groupby(df["player_code"])
        .rolling(window=w, min_periods=1)
        .mean()
        .reset_index(level=0, drop=True)
    )

df["history_len"] = df.groupby("player_code").cumcount()

active_code = df.groupby("player_code")["total_points"].sum().idxmax()
cols = ["name", "round", "total_points", "points_mean_3", "points_mean_5", "history_len"]
print(f"First 8 rows for player_code={active_code}:")
print(df[df["player_code"] == active_code][cols].head(8).to_string(index=False))

eligible = df[df["history_len"] >= 5].sample(n=200, random_state=42)
for idx, row in eligible.iterrows():
    p_rows = df[(df["player_code"] == row["player_code"]) & (df.index < idx)]
    expected_mean_5 = p_rows["total_points"].tail(5).mean()
    assert np.isclose(row["points_mean_5"], expected_mean_5), f"Mismatch at idx={idx}"
print("\nLeakage test passed")

print("\nCorrelation with total_points:")
for col in ("points_mean_3", "points_mean_5", "points_mean_10", "history_len"):
    print(f"  {col}: {df[col].corr(df['total_points']):.4f}")

df.to_csv(OUT_PATH, index=False)
print(f"\nSaved to {OUT_PATH}")
