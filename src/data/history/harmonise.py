"""Schema harmonisation, encoding fallback, and validation reporting."""

from __future__ import annotations

from dataclasses import dataclass
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[3]
REPORTS_PATH = PROJECT_ROOT / "reports" / "data_coverage.md"

KEY_COLUMNS = (
    "xP",
    "expected_goals",
    "expected_assists",
    "expected_goal_involvements",
    "expected_goals_conceded",
    "starts",
    "clean_sheets",
    "bps",
    "ict_index",
    "creativity",
    "influence",
    "threat",
    "value",
    "selected",
    "transfers_in",
    "transfers_out",
)

HARMONISED_NUMERIC_COLS = (
    "element",
    "fixture",
    "round",
    "opponent_team",
    "minutes",
    "total_points",
    "goals_scored",
    "assists",
    "clean_sheets",
    "goals_conceded",
    "own_goals",
    "penalties_saved",
    "penalties_missed",
    "yellow_cards",
    "red_cards",
    "saves",
    "bonus",
    "bps",
    "influence",
    "creativity",
    "threat",
    "ict_index",
    "expected_goals",
    "expected_assists",
    "expected_goal_involvements",
    "expected_goals_conceded",
    "xP",
    "starts",
    "value",
    "selected",
    "transfers_in",
    "transfers_out",
    "transfers_balance",
)


@dataclass
class SeasonValidation:
    season: str
    n_players: int
    n_gameweeks: int
    n_rows: int
    missing_pct: dict[str, float]
    duplicate_count: int
    points_mismatch_count: int
    minutes_out_of_range: int
    price_out_of_range: int
    multi_team_same_gw: int
    unmatched_players: int
    has_xg: bool
    gw_shortfall: bool


def read_csv_with_fallback(path: Path, season: str | None = None) -> pd.DataFrame:
    """Read a CSV file decoding with utf-8 first, falling back to latin-1."""
    raw_bytes = path.read_bytes()
    try:
        text_data = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text_data = raw_bytes.decode("latin-1")
    df = pd.read_csv(StringIO(text_data), low_memory=False)
    if season is not None and "season" not in df.columns:
        df["season"] = season
    return df


def harmonise_merged_gw(
    gw_df: pd.DataFrame,
    season: str,
    players_raw_df: pd.DataFrame | None = None,
    teams_df: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, int]:
    """Harmonise merged_gw.csv schema, map player_code & team_name, and flag DGWs."""
    df = gw_df.copy()
    df["season"] = season

    if "GW" in df.columns and "round" not in df.columns:
        df["round"] = df["GW"]
    if "round" not in df.columns:
        df["round"] = np.nan

    for col in HARMONISED_NUMERIC_COLS:
        if col not in df.columns:
            df[col] = np.nan
        else:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "was_home" in df.columns:
        df["was_home"] = df["was_home"].map(
            lambda v: True if str(v).strip().lower() in ("true", "1") else (False if str(v).strip().lower() in ("false", "0") else np.nan)
        )
    else:
        df["was_home"] = np.nan

    unmatched_players = 0
    if players_raw_df is not None and {"id", "code"}.issubset(players_raw_df.columns):
        code_map = (
            players_raw_df[["id", "code"]]
            .dropna(subset=["id", "code"])
            .drop_duplicates(subset=["id"])
            .set_index("id")["code"]
        )
        df["player_code"] = df["element"].map(code_map)
        unmatched_players = int(df["player_code"].isna().sum())
    else:
        df["player_code"] = np.nan
        unmatched_players = len(df)

    if teams_df is not None and {"id", "name"}.issubset(teams_df.columns) and "team" in df.columns:
        team_map = teams_df.dropna(subset=["id"]).drop_duplicates(subset=["id"]).set_index("id")["name"]
        df["team_name"] = pd.to_numeric(df["team"], errors="coerce").map(team_map)
    elif "team" in df.columns:
        df["team_name"] = df["team"].astype(str)
    else:
        df["team_name"] = np.nan

    key_col = "player_code" if df["player_code"].notna().any() else "element"
    gw_counts = df.groupby([key_col, "round"], dropna=False)[key_col].transform("count")
    df["is_dgw"] = gw_counts > 1

    return df, unmatched_players


def validate_season(
    df: pd.DataFrame,
    season: str,
    unmatched_players: int,
) -> SeasonValidation:
    """Compute data quality metrics and sanity checks for a harmonised season."""
    n_rows = len(df)
    player_col = "player_code" if df["player_code"].notna().any() else "element"
    n_players = int(df[player_col].nunique(dropna=True))
    n_gameweeks = int(df["round"].nunique(dropna=True))
    gw_shortfall = n_gameweeks < 38

    missing_pct = {
        col: 100.0 if n_rows == 0 else round(float(df[col].isna().mean() * 100.0), 2)
        for col in KEY_COLUMNS
    }

    dup_cols = [c for c in ("season", player_col, "round", "fixture") if c in df.columns]
    duplicate_count = int(df.duplicated(subset=dup_cols).sum()) if dup_cols else 0

    minutes_oor = int(((df["minutes"] < 0) | (df["minutes"] > 120)).fillna(False).sum())
    price_oor = int(((df["value"] < 30) | (df["value"] > 200)).fillna(False).sum())

    multi_team_same_gw = 0
    if "team_name" in df.columns and df["team_name"].notna().any():
        team_counts = df.groupby([player_col, "round"])["team_name"].nunique(dropna=True)
        multi_team_same_gw = int((team_counts > 1).sum())

    points_mismatch = 0
    if "total_points" in df.columns and "minutes" in df.columns:
        valid = df[df["total_points"].notna() & df["minutes"].notna()]
        points_mismatch = int(((valid["total_points"] < -10) | (valid["total_points"] > 40)).sum())

    has_xg = missing_pct.get("expected_goals", 100.0) < 50.0

    return SeasonValidation(
        season=season,
        n_players=n_players,
        n_gameweeks=n_gameweeks,
        n_rows=n_rows,
        missing_pct=missing_pct,
        duplicate_count=duplicate_count,
        points_mismatch_count=points_mismatch,
        minutes_out_of_range=minutes_oor,
        price_out_of_range=price_oor,
        multi_team_same_gw=multi_team_same_gw,
        unmatched_players=unmatched_players,
        has_xg=has_xg,
        gw_shortfall=gw_shortfall,
    )


def generate_validation_report(
    validations: list[SeasonValidation],
    output_path: Path = REPORTS_PATH,
) -> str:
    """Build and save reports/data_coverage.md."""
    lines = [
        "# Historical FPL Data Coverage & Validation Report",
        "",
        "## Per-Season Summary",
        "",
        "| Season | Players | GWs | Rows | Duplicates | Unmatched Players | Min OOR | Price OOR | Multi-Team GW | GW Shortfall |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
    ]
    for v in validations:
        lines.append(
            f"| {v.season} | {v.n_players} | {v.n_gameweeks} | {v.n_rows} | {v.duplicate_count} | "
            f"{v.unmatched_players} | {v.minutes_out_of_range} | {v.price_out_of_range} | "
            f"{v.multi_team_same_gw} | {'YES' if v.gw_shortfall else 'NO'} |"
        )

    lines.extend([
        "",
        "## Feature Safety by Season",
        "",
        "| Season | Basic Features | xG / xA Features | Back-Testing |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for v in validations:
        basic_ok = v.n_rows > 0 and v.n_gameweeks >= 10
        xg_ok = v.has_xg
        bt_ok = v.n_gameweeks >= 30
        lines.append(
            f"| {v.season} | {'SAFE' if basic_ok else 'NO'} | {'SAFE' if xg_ok else 'NO'} | {'SAFE' if bt_ok else 'NO'} |"
        )

    lines.extend([
        "",
        "## Data Leakage Note",
        "",
        "> **IMPORTANT:** No rolling or lag features were created during this collection and harmonisation step. "
        "All downstream feature engineering (`ml/features/`) **must** strictly use only gameweeks prior to the target "
        "gameweek (`gameweek < target_gw`, e.g., `shift(1)`) to prevent target leakage.",
        "",
    ])

    report = "\n".join(lines)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    return report
