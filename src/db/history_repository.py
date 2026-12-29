"""PostgreSQL migration and idempotent per-season upsert loader."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_002_PATH = Path(__file__).resolve().parent / "migrations" / "002_historical_seasons_columns.sql"


def apply_migration_002(engine: Engine) -> None:
    """Apply migration 002 to add historical season columns idempotently."""
    sql = MIGRATION_002_PATH.read_text(encoding="utf-8")
    with engine.begin() as conn:
        for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
            conn.execute(text(stmt))


def upsert_season_to_db(
    engine: Engine,
    season: str,
    gw_df: pd.DataFrame,
    players_raw_df: pd.DataFrame | None,
    teams_df: pd.DataFrame | None,
    fixtures_df: pd.DataFrame | None,
) -> None:
    """Upsert one season's teams, players, fixtures, and gameweek_stats in a transaction."""
    with engine.begin() as conn:
        if teams_df is not None and {"id", "name", "short_name"}.issubset(teams_df.columns):
            team_rows = [
                {
                    "season": season,
                    "id": int(r["id"]),
                    "name": str(r["name"]),
                    "short_name": str(r["short_name"]),
                    "strength": int(r["strength"]) if pd.notna(r.get("strength")) else None,
                }
                for _, r in teams_df.dropna(subset=["id"]).iterrows()
            ]
        elif players_raw_df is not None and "team" in players_raw_df.columns:
            team_ids = sorted({int(t) for t in players_raw_df["team"].dropna().unique()})
            team_rows = [
                {
                    "season": season,
                    "id": tid,
                    "name": f"Team {tid}",
                    "short_name": f"T{tid:02d}",
                    "strength": None,
                }
                for tid in team_ids
            ]
        else:
            team_rows = []

        if team_rows:
            conn.execute(
                text("""
                    INSERT INTO teams (season, id, name, short_name, strength)
                    VALUES (:season, :id, :name, :short_name, :strength)
                    ON CONFLICT (season, id) DO UPDATE SET
                        name = EXCLUDED.name,
                        short_name = EXCLUDED.short_name,
                        strength = EXCLUDED.strength
                """),
                team_rows,
            )

        if players_raw_df is not None and {"id", "code", "web_name"}.issubset(players_raw_df.columns):
            p_rows = []
            ps_rows = []
            pos_map = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
            for _, r in players_raw_df.dropna(subset=["id", "code"]).iterrows():
                p_rows.append({
                    "code": int(r["code"]),
                    "first_name": str(r.get("first_name", "")) if pd.notna(r.get("first_name")) else None,
                    "second_name": str(r.get("second_name", "")) if pd.notna(r.get("second_name")) else None,
                    "web_name": str(r["web_name"]),
                })
                if pd.notna(r.get("team")):
                    ps_rows.append({
                        "season": season,
                        "element_id": int(r["id"]),
                        "code": int(r["code"]),
                        "team_id": int(r["team"]),
                        "position": pos_map.get(int(r.get("element_type", 0)), "UNK"),
                        "now_cost": int(r.get("now_cost", 0)) if pd.notna(r.get("now_cost")) else 0,
                    })
            if p_rows:
                conn.execute(
                    text("""
                        INSERT INTO players (code, first_name, second_name, web_name)
                        VALUES (:code, :first_name, :second_name, :web_name)
                        ON CONFLICT (code) DO UPDATE SET
                            first_name = EXCLUDED.first_name,
                            second_name = EXCLUDED.second_name,
                            web_name = EXCLUDED.web_name
                    """),
                    p_rows,
                )
            if ps_rows:
                conn.execute(
                    text("""
                        INSERT INTO player_seasons (season, element_id, code, team_id, position, now_cost)
                        VALUES (:season, :element_id, :code, :team_id, :position, :now_cost)
                        ON CONFLICT (season, element_id) DO UPDATE SET
                            code = EXCLUDED.code,
                            team_id = EXCLUDED.team_id,
                            position = EXCLUDED.position,
                            now_cost = EXCLUDED.now_cost
                    """),
                    ps_rows,
                )

        if fixtures_df is not None and {"id", "team_h", "team_a"}.issubset(fixtures_df.columns):
            f_rows = [
                {
                    "season": season,
                    "id": int(r["id"]),
                    "gameweek": int(r["event"]) if pd.notna(r.get("event")) else None,
                    "home_team_id": int(r["team_h"]),
                    "away_team_id": int(r["team_a"]),
                    "home_difficulty": int(r["team_h_difficulty"]) if pd.notna(r.get("team_h_difficulty")) else None,
                    "away_difficulty": int(r["team_a_difficulty"]) if pd.notna(r.get("team_a_difficulty")) else None,
                    "home_score": int(r["team_h_score"]) if pd.notna(r.get("team_h_score")) else None,
                    "away_score": int(r["team_a_score"]) if pd.notna(r.get("team_a_score")) else None,
                    "kickoff_time": str(r["kickoff_time"]) if pd.notna(r.get("kickoff_time")) else None,
                    "finished": bool(r["finished"]) if pd.notna(r.get("finished")) else None,
                }
                for _, r in fixtures_df.dropna(subset=["id", "team_h", "team_a"]).iterrows()
            ]
            if f_rows:
                conn.execute(
                    text("""
                        INSERT INTO fixtures (
                            season, id, gameweek, home_team_id, away_team_id,
                            home_difficulty, away_difficulty, home_score, away_score,
                            kickoff_time, finished
                        )
                        VALUES (
                            :season, :id, :gameweek, :home_team_id, :away_team_id,
                            :home_difficulty, :away_difficulty, :home_score, :away_score,
                            :kickoff_time, :finished
                        )
                        ON CONFLICT (season, id) DO UPDATE SET
                            gameweek = EXCLUDED.gameweek,
                            finished = EXCLUDED.finished,
                            home_score = EXCLUDED.home_score,
                            away_score = EXCLUDED.away_score
                    """),
                    f_rows,
                )

        valid_gw = gw_df.dropna(subset=["element", "fixture", "round"]).copy()
        if valid_gw.empty:
            return

        valid_gw = valid_gw.drop_duplicates(subset=["element", "fixture"], keep="last")

        def _opt_int(val: Any) -> int | None:
            return int(val) if pd.notna(val) else None

        def _opt_float(val: Any) -> float | None:
            return float(val) if pd.notna(val) else None

        gw_rows = []
        for _, r in valid_gw.iterrows():
            val_raw = _opt_float(r.get("value"))
            price_gbp = round(val_raw / 10.0, 2) if val_raw is not None else None
            gw_rows.append({
                "season": season,
                "element_id": int(r["element"]),
                "fixture_id": int(r["fixture"]),
                "gameweek": int(r["round"]),
                "player_code": _opt_int(r.get("player_code")),
                "opponent_team": _opt_int(r.get("opponent_team")),
                "was_home": bool(r["was_home"]) if pd.notna(r.get("was_home")) else None,
                "minutes": _opt_int(r.get("minutes")),
                "total_points": _opt_int(r.get("total_points")),
                "goals_scored": _opt_int(r.get("goals_scored")),
                "assists": _opt_int(r.get("assists")),
                "clean_sheets": _opt_int(r.get("clean_sheets")),
                "goals_conceded": _opt_int(r.get("goals_conceded")),
                "saves": _opt_int(r.get("saves")),
                "bonus": _opt_int(r.get("bonus")),
                "bps": _opt_int(r.get("bps")),
                "influence": _opt_float(r.get("influence")),
                "creativity": _opt_float(r.get("creativity")),
                "threat": _opt_float(r.get("threat")),
                "ict_index": _opt_float(r.get("ict_index")),
                "expected_goals": _opt_float(r.get("expected_goals")),
                "expected_assists": _opt_float(r.get("expected_assists")),
                "expected_goal_involvements": _opt_float(r.get("expected_goal_involvements")),
                "expected_goals_conceded": _opt_float(r.get("expected_goals_conceded")),
                "xp": _opt_float(r.get("xP")),
                "starts": _opt_int(r.get("starts")),
                "selected": _opt_int(r.get("selected")),
                "transfers_in": _opt_int(r.get("transfers_in")),
                "transfers_out": _opt_int(r.get("transfers_out")),
                "transfers_balance": _opt_int(r.get("transfers_balance")),
                "value": price_gbp,
                "is_dgw": bool(r.get("is_dgw", False)),
            })

        if players_raw_df is not None and gw_rows:
            conn.execute(
                text("""
                    INSERT INTO gameweek_stats (
                        season, element_id, fixture_id, gameweek, player_code,
                        opponent_team, was_home, minutes, total_points, goals_scored,
                        assists, clean_sheets, goals_conceded, saves, bonus, bps,
                        influence, creativity, threat, ict_index,
                        expected_goals, expected_assists, expected_goal_involvements,
                        expected_goals_conceded, xp, starts, selected,
                        transfers_in, transfers_out, transfers_balance, value, is_dgw
                    )
                    VALUES (
                        :season, :element_id, :fixture_id, :gameweek, :player_code,
                        :opponent_team, :was_home, :minutes, :total_points, :goals_scored,
                        :assists, :clean_sheets, :goals_conceded, :saves, :bonus, :bps,
                        :influence, :creativity, :threat, :ict_index,
                        :expected_goals, :expected_assists, :expected_goal_involvements,
                        :expected_goals_conceded, :xp, :starts, :selected,
                        :transfers_in, :transfers_out, :transfers_balance, :value, :is_dgw
                    )
                    ON CONFLICT (season, element_id, fixture_id) DO UPDATE SET
                        player_code = EXCLUDED.player_code,
                        total_points = EXCLUDED.total_points,
                        minutes = EXCLUDED.minutes,
                        expected_goals = EXCLUDED.expected_goals,
                        expected_assists = EXCLUDED.expected_assists,
                        is_dgw = EXCLUDED.is_dgw
                """),
                gw_rows,
            )
