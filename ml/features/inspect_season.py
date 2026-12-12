"""Step 1 of feature engineering: load and inspect 2023-24 raw FPL data."""

from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw/2023-24")
gw_df = pd.read_csv(RAW_DIR / "gws" / "merged_gw.csv", low_memory=False)
players_df = pd.read_csv(RAW_DIR / "players_raw.csv", low_memory=False)

print("1. Shape & Columns:")
print(f"   merged_gw: {gw_df.shape}")
print(f"   players_raw: {players_df.shape}")
print(f"   merged_gw columns: {list(gw_df.columns)}\n")

cols = ["name", "position", "team", "round", "minutes", "total_points", "value", "was_home"]
print("2. First 5 rows:")
print(gw_df[cols].head(5).to_string(index=False), "\n")

print("3. Gameweek range & unique players:")
print(f"   Gameweeks: {int(gw_df['round'].min())} to {int(gw_df['round'].max())}")
print(f"   Unique players (element): {gw_df['element'].nunique()}\n")

print("4. Top 10 columns by missing values:")
print(gw_df.isna().sum().sort_values(ascending=False).head(10), "\n")

print("5. xG / xA columns exist:")
print(f"   expected_goals: {'expected_goals' in gw_df.columns}")
print(f"   expected_assists: {'expected_assists' in gw_df.columns}")
