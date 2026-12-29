"""Load and harmonise the historical FPL CSV files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

SEASONS = ("2022-23", "2023-24", "2024-25", "2025-26", "2026-27")


@dataclass
class SeasonData:
    """Source tables for a single season; player identity is represented by code."""

    season: str
    gameweeks: pd.DataFrame
    players: pd.DataFrame
    fixtures: pd.DataFrame


def load_seasons(
    raw_root: Path = Path("data/raw"),
    seasons: tuple[str, ...] = SEASONS,
) -> list[SeasonData]:
    """Read each season and map its local element IDs to stable player codes."""
    loaded = []
    for season in seasons:
        season_dir = raw_root / season
        gameweek_path = season_dir / "gws" / "merged_gw.csv"
        players_path = season_dir / "players_raw.csv"
        missing = [path for path in (gameweek_path, players_path) if not path.exists()]
        if missing:
            raise FileNotFoundError(f"Missing source file(s) for {season}: {missing}")

        gameweeks = pd.read_csv(gameweek_path, low_memory=False)
        players = pd.read_csv(players_path, low_memory=False)
        fixtures_path = season_dir / "fixtures.csv"
        fixtures = (
            pd.read_csv(fixtures_path, low_memory=False)
            if fixtures_path.exists()
            else pd.DataFrame()
        )
        required = {"id", "code", "element_type", "team"}
        if not required.issubset(players.columns):
            raise ValueError(f"{players_path} must contain {sorted(required)}")
        if not {"element", "round", "fixture"}.issubset(gameweeks.columns):
            raise ValueError(f"{gameweek_path} must contain element, round, and fixture")

        player_map = players[["id", "code", "element_type", "team"]].rename(
            columns={"id": "element", "team": "team_id"}
        )
        player_map = player_map.dropna(subset=["element", "code"]).drop_duplicates("element")
        # Element IDs change between seasons; use them only to map that season's rows.
        gameweeks = gameweeks.merge(player_map, on="element", how="left", validate="many_to_one")
        gameweeks["player_code"] = pd.to_numeric(gameweeks["code"], errors="coerce")
        gameweeks = gameweeks.dropna(subset=["player_code", "round", "fixture"]).copy()
        gameweeks["player_code"] = gameweeks["player_code"].astype("int64").astype(str)
        gameweeks["season"] = season

        position = gameweeks.get("position", pd.Series(index=gameweeks.index, dtype="object"))
        position = position.fillna("").astype(str).str.upper().replace({"GKP": "GK"})
        is_assistant_manager = position.eq("AM") | pd.to_numeric(
            gameweeks["element_type"], errors="coerce"
        ).eq(5)
        gameweeks = gameweeks.loc[~is_assistant_manager].copy()
        gameweeks["position"] = position.loc[gameweeks.index].replace("", "UNK")

        if "was_home" in gameweeks:
            gameweeks["was_home"] = gameweeks["was_home"].map(
                lambda value: str(value).strip().lower() in {"true", "1"}
            )
        else:
            gameweeks["was_home"] = False

        for column in (
            "value", "minutes", "starts", "total_points",
            "expected_goal_involvements", "expected_goals",
            "expected_goals_conceded", "ict_index", "bps", "team_id",
            "opponent_team", "round", "fixture",
        ):
            if column not in gameweeks:
                gameweeks[column] = pd.NA
            gameweeks[column] = pd.to_numeric(gameweeks[column], errors="coerce")

        if {"id", "team_h", "team_a"}.issubset(fixtures.columns):
            fixture_teams = fixtures[["id", "team_h", "team_a"]].rename(
                columns={"id": "fixture", "team_h": "team_home", "team_a": "team_away"}
            )
            for column in ("fixture", "team_home", "team_away"):
                fixture_teams[column] = pd.to_numeric(fixture_teams[column], errors="coerce")
            gameweeks = gameweeks.merge(
                fixture_teams, on="fixture", how="left", validate="many_to_one"
            )
            gameweeks["team_id"] = gameweeks["team_home"].where(
                gameweeks["was_home"], gameweeks["team_away"]
            ).fillna(gameweeks["team_id"])
            gameweeks.drop(columns=["team_home", "team_away"], inplace=True)

        # Older merged_gw files lack starts; 60+ minutes is a documented proxy.
        if gameweeks["starts"].isna().all():
            gameweeks["starts"] = gameweeks["minutes"].ge(60).astype(int)
        else:
            gameweeks["starts"] = gameweeks["starts"].fillna(
                gameweeks["minutes"].ge(60).astype(int)
            )
        gameweeks["price"] = gameweeks["value"] / 10.0
        gameweeks["kickoff_time"] = pd.to_datetime(
            gameweeks.get("kickoff_time"), utc=True, errors="coerce"
        )
        if {"event", "kickoff_time"}.issubset(fixtures.columns):
            deadlines = fixtures[["event", "kickoff_time"]].copy()
            deadlines["event"] = pd.to_numeric(deadlines["event"], errors="coerce")
            deadlines["kickoff_time"] = pd.to_datetime(
                deadlines["kickoff_time"], utc=True, errors="coerce"
            )
            deadlines = (
                deadlines.dropna(subset=["event", "kickoff_time"])
                .groupby("event", as_index=False)["kickoff_time"]
                .min()
                .rename(columns={"event": "round", "kickoff_time": "gameweek_deadline"})
            )
            gameweeks = gameweeks.merge(
                deadlines, on="round", how="left", validate="many_to_one"
            )
        else:
            gameweeks["gameweek_deadline"] = pd.NaT
        fallback_deadline = gameweeks.groupby("round")["kickoff_time"].transform("min")
        gameweeks["gameweek_deadline"] = gameweeks["gameweek_deadline"].fillna(
            fallback_deadline
        )
        gameweeks = gameweeks.dropna(subset=["kickoff_time", "team_id", "opponent_team"])
        loaded.append(SeasonData(season, gameweeks, players, fixtures))

    return loaded
