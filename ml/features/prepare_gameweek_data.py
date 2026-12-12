"""Step 2 of feature engineering: prepare and sort 2023-24 gameweek data."""

from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw/2023-24")
OUT_PATH = Path("data/processed/prepared_2023_24.csv")

gw_df = pd.read_csv(RAW_DIR / "gws" / "merged_gw.csv", low_memory=False)
players_df = pd.read_csv(RAW_DIR / "players_raw.csv", usecols=["id", "code"])
players_df = players_df.rename(columns={"id": "element", "code": "player_code"})

df = gw_df.merge(players_df, on="element", how="left")
print(f"Rows without player_code: {df['player_code'].isna().sum()}")

df["kickoff_time"] = pd.to_datetime(df["kickoff_time"], utc=True, errors="coerce")
df = df.dropna(subset=["kickoff_time"]).copy()

df["price"] = df["value"] / 10.0
df["was_home"] = df["was_home"].astype(int)
df["position"] = df["position"].replace({"GKP": "GK"})

df = df.sort_values(["player_code", "kickoff_time", "fixture"]).reset_index(drop=True)

gw_counts = df.groupby(["player_code", "round"])["fixture"].transform("count")
df["is_dgw"] = (gw_counts > 1).astype(int)
print(f"Double gameweek rows: {df['is_dgw'].sum()}")

print(f"Shape: {df.shape}")
print(f"Unique player_code: {df['player_code'].nunique()}")

sample_code = df["player_code"].iloc[0]
sample_cols = ["name", "round", "kickoff_time", "minutes", "total_points", "price"]
print(f"\nFirst 5 rows for player_code={sample_code}:")
print(df[df["player_code"] == sample_code][sample_cols].head(5).to_string(index=False))

OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUT_PATH, index=False)
print(f"\nSaved to {OUT_PATH}")
