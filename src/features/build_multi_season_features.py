"""Build leakage-free multi-season feature dataset across all available FPL seasons."""

from __future__ import annotations

from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.harmonise import read_csv_with_fallback

RAW_ROOT = Path("data/raw")
OUT_PATH = Path("data/features/features_all_seasons.parquet")
SEASON_RE = re.compile(r"^\d{4}-\d{2}$")

STAT_PREFIXES = {
    "total_points": ("points", (3, 5, 10)),
    "minutes": ("minutes", (3, 5)),
    "expected_goals": ("xg", (3, 5)),
    "expected_assists": ("xa", (3, 5)),
    "expected_goal_involvements": ("xgi", (3, 5)),
    "ict_index": ("ict", (3, 5)),
    "bps": ("bps", (3, 5)),
    "price": ("price", (3, 5)),
    "starts": ("starts", (3, 5)),
    "selected": ("selected", (3, 5)),
    "transfers_balance": ("transfers_balance", (3, 5)),
}

__all__ = ["build_all_features", "main", "prepare_season"]


def prepare_season(season_dir: Path) -> pd.DataFrame | None:
    """Load, clean, and attach fixture/opponent context for one season."""
    gw_path = season_dir / "gws" / "merged_gw.csv"
    players_path = season_dir / "players_raw.csv"
    if not gw_path.exists() or not players_path.exists():
        return None

    season = season_dir.name
    gw_df = read_csv_with_fallback(gw_path, season=season)
    df = gw_df.copy()
    df["season"] = season
    players_df = read_csv_with_fallback(players_path)[["id", "code", "element_type"]].rename(
        columns={"id": "element", "code": "player_code"}
    )

    df = df.merge(players_df, on="element", how="left")
    df["kickoff_time"] = pd.to_datetime(df["kickoff_time"], utc=True, errors="coerce")
    df = df.dropna(subset=["kickoff_time", "player_code"]).copy()

    if "round" not in df.columns and "GW" in df.columns:
        df["round"] = df["GW"]

    # Position: use merged_gw position if present, else map from players_raw element_type
    pos_map = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
    if "position" in df.columns:
        df["position"] = df["position"].replace({"GKP": "GK"})
    else:
        df["position"] = df["element_type"].map(pos_map).fillna("UNK")

    df["price"] = pd.to_numeric(df["value"], errors="coerce") / 10.0
    df["was_home"] = df["was_home"].map(lambda v: 1 if str(v).strip().lower() in ("true", "1") else 0)

    # Ensure numeric stat columns exist (NaN if missing in older seasons)
    for col in (
        "total_points", "minutes", "expected_goals", "expected_assists",
        "expected_goal_involvements", "expected_goals_conceded", "ict_index", "bps",
        "opponent_team", "fixture", "round", "starts", "selected",
        "transfers_in", "transfers_out", "transfers_balance",
    ):
        df[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else np.nan

    gw_counts = df.groupby(["player_code", "round"])["fixture"].transform("count")
    df["is_dgw"] = (gw_counts > 1).astype(int)

    # Fixture Difficulty & Lagged Opponent Strength (if fixtures.csv exists)
    fixtures_path = season_dir / "fixtures.csv"
    if fixtures_path.exists():
        fixtures = read_csv_with_fallback(fixtures_path)
        fixtures["kickoff_time"] = pd.to_datetime(fixtures["kickoff_time"], utc=True, errors="coerce")

        fdr_cols = fixtures[["id", "team_h_difficulty", "team_a_difficulty"]].rename(columns={"id": "fixture"})
        df = df.merge(fdr_cols, on="fixture", how="left")
        df["fdr"] = np.where(df["was_home"] == 1, df["team_h_difficulty"], df["team_a_difficulty"])
        df["opp_fdr"] = np.where(df["was_home"] == 1, df["team_a_difficulty"], df["team_h_difficulty"])
        df = df.drop(columns=["team_h_difficulty", "team_a_difficulty"])

        home_rows = fixtures[["id", "kickoff_time", "team_h", "team_h_score", "team_a_score"]].rename(
            columns={"id": "fixture", "team_h": "team_id", "team_h_score": "gf", "team_a_score": "ga"}
        )
        away_rows = fixtures[["id", "kickoff_time", "team_a", "team_a_score", "team_h_score"]].rename(
            columns={"id": "fixture", "team_a": "team_id", "team_a_score": "gf", "team_h_score": "ga"}
        )
        team_matches = pd.concat([home_rows, away_rows], ignore_index=True)

        fix_home_map = fixtures.set_index("id")["team_h"]
        fix_away_map = fixtures.set_index("id")["team_a"]
        team_xgc = (
            df.assign(
                team_id=np.where(
                    df["was_home"] == 1,
                    df["fixture"].map(fix_home_map),
                    df["fixture"].map(fix_away_map),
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
        df = df.merge(opp_features, on=["opponent_team", "fixture"], how="left")

        df["team_id"] = np.where(
            df["was_home"] == 1,
            df["fixture"].map(fix_home_map),
            df["fixture"].map(fix_away_map),
        )
        own_features = team_matches[
            ["team_id", "fixture", "opp_goals_scored_mean_5", "opp_goals_conceded_mean_5", "opp_xgc_mean_5"]
        ].rename(
            columns={
                "opp_goals_scored_mean_5": "team_goals_scored_mean_5",
                "opp_goals_conceded_mean_5": "team_goals_conceded_mean_5",
                "opp_xgc_mean_5": "team_xgc_mean_5",
            }
        )
        df = df.merge(own_features, on=["team_id", "fixture"], how="left")
    else:
        for col in ("fdr", "opp_fdr", "opp_goals_scored_mean_5", "opp_goals_conceded_mean_5", "opp_xgc_mean_5"):
            df[col] = np.nan
        df["team_id"] = np.nan
        for col in ("team_goals_scored_mean_5", "team_goals_conceded_mean_5", "team_xgc_mean_5"):
            df[col] = np.nan

    keep_cols = [
        "season", "player_code", "element", "name", "position", "round", "fixture",
        "kickoff_time", "team_id", "opponent_team", "was_home", "is_dgw", "price",
        "fdr", "opp_fdr", "opp_goals_scored_mean_5", "opp_goals_conceded_mean_5", "opp_xgc_mean_5",
        "team_goals_scored_mean_5", "team_goals_conceded_mean_5", "team_xgc_mean_5",
        "minutes", "total_points", "expected_goals", "expected_assists",
        "expected_goal_involvements", "expected_goals_conceded", "ict_index", "bps",
        "starts", "selected", "transfers_in", "transfers_out", "transfers_balance",
    ]
    return df[[c for c in keep_cols if c in df.columns]]


def build_all_features(raw_root: Path = RAW_ROOT) -> pd.DataFrame:
    """Combine all seasons and compute season-local strictly lagged player features."""
    season_dirs = sorted(
        d for d in raw_root.iterdir() if d.is_dir() and SEASON_RE.match(d.name)
    )
    frames = []
    for s_dir in season_dirs:
        prepared = prepare_season(s_dir)
        if prepared is not None:
            print(f"Prepared {s_dir.name}: {len(prepared)} rows")
            frames.append(prepared)

    if not frames:
        raise ValueError(f"No feature-ready season directories found under {raw_root}")

    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["player_code", "kickoff_time", "fixture"]).reset_index(drop=True)

    player_group = ["season", "player_code"]
    df["history_len"] = df.groupby(player_group).cumcount()

    for src_col, (prefix, windows) in STAT_PREFIXES.items():
        if src_col not in df.columns:
            df[src_col] = np.nan
        shifted = df.groupby(player_group, sort=False)[src_col].shift(1)
        for w in windows:
            df[f"{prefix}_mean_{w}"] = (
                shifted.groupby([df["season"], df["player_code"]], sort=False)
                .rolling(window=w, min_periods=1)
                .mean()
                .reset_index(level=[0, 1], drop=True)
            )

    df["started_last_game"] = df.groupby(player_group, sort=False)["starts"].shift(1)
    df["minutes_last_game"] = df.groupby(player_group, sort=False)["minutes"].shift(1)
    df["points_per_minute_last_game"] = (
        df.groupby(player_group, sort=False)["total_points"].shift(1)
        .div(df.groupby(player_group, sort=False)["minutes"].shift(1).replace(0, np.nan))
    )

    # Leakage test on up to 200 eligible rows within the same season.
    eligible = df[df["history_len"] >= 5]
    if len(eligible) > 200:
        eligible = eligible.sample(n=200, random_state=42)
    for idx, row in eligible.iterrows():
        p_rows = df[
            (df["season"] == row["season"])
            & (df["player_code"] == row["player_code"])
            & (df.index < idx)
        ]
        assert np.isclose(row["points_mean_5"], p_rows["total_points"].tail(5).mean()), f"Points leakage at {idx}"
        assert np.isclose(row["minutes_mean_5"], p_rows["minutes"].tail(5).mean()), f"Minutes leakage at {idx}"
    print("Multi-season leakage test passed")
    return df


def main() -> None:
    df = build_all_features()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT_PATH, index=False)
    print(f"Saved {df.shape} across {df['season'].nunique()} seasons to {OUT_PATH}")


if __name__ == "__main__":
    main()
