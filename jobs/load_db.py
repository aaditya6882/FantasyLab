"""Load a raw FPL snapshot (data/raw/<date>/) into PostgreSQL. Idempotent."""
import glob
import json
import os
import pathlib

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")
engine = create_engine(os.environ["DATABASE_URL"])

SEASON = "2026-27"
snap = pathlib.Path(sorted(glob.glob(str(PROJECT_ROOT / "data" / "raw" / "*" / "bootstrap-static.json")))[-1]).parent
print("loading snapshot:", snap)

bootstrap = json.loads((snap / "bootstrap-static.json").read_text(encoding="utf-8"))
fixtures = json.loads((snap / "fixtures.json").read_text(encoding="utf-8"))
pos = {t["id"]: t["singular_name_short"] for t in bootstrap["element_types"]}


def upsert(conn, sql, rows, label):
    if rows:
        conn.execute(text(sql), rows)
    print(f"{label}: {len(rows)} rows")


with engine.begin() as conn:
    upsert(conn, """
        INSERT INTO teams (season, id, name, short_name, strength)
        VALUES (:season, :id, :name, :short_name, :strength)
        ON CONFLICT (season, id) DO UPDATE SET
            name = EXCLUDED.name, short_name = EXCLUDED.short_name, strength = EXCLUDED.strength
    """, [{"season": SEASON, **{k: t[k] for k in ("id", "name", "short_name", "strength")}}
          for t in bootstrap["teams"]], "teams")

    upsert(conn, """
        INSERT INTO players (code, first_name, second_name, web_name)
        VALUES (:code, :first_name, :second_name, :web_name)
        ON CONFLICT (code) DO UPDATE SET
            first_name = EXCLUDED.first_name, second_name = EXCLUDED.second_name,
            web_name = EXCLUDED.web_name
    """, [{k: p[k] for k in ("code", "first_name", "second_name", "web_name")}
          for p in bootstrap["elements"]], "players")

    upsert(conn, """
        INSERT INTO player_seasons (season, element_id, code, team_id, position, now_cost)
        VALUES (:season, :element_id, :code, :team_id, :position, :now_cost)
        ON CONFLICT (season, element_id) DO UPDATE SET
            team_id = EXCLUDED.team_id, position = EXCLUDED.position, now_cost = EXCLUDED.now_cost
    """, [{"season": SEASON, "element_id": p["id"], "code": p["code"], "team_id": p["team"],
           "position": pos[p["element_type"]], "now_cost": p["now_cost"]}
          for p in bootstrap["elements"]], "player_seasons")

    upsert(conn, """
        INSERT INTO fixtures (season, id, gameweek, home_team_id, away_team_id,
            home_difficulty, away_difficulty, home_score, away_score, kickoff_time, finished)
        VALUES (:season, :id, :event, :team_h, :team_a, :team_h_difficulty,
            :team_a_difficulty, :team_h_score, :team_a_score, :kickoff_time, :finished)
        ON CONFLICT (season, id) DO UPDATE SET
            gameweek = EXCLUDED.gameweek, home_score = EXCLUDED.home_score,
            away_score = EXCLUDED.away_score, kickoff_time = EXCLUDED.kickoff_time,
            finished = EXCLUDED.finished
    """, [{"season": SEASON, **f} for f in
          ({k: f.get(k) for k in ("id", "event", "team_h", "team_a", "team_h_difficulty",
                                  "team_a_difficulty", "team_h_score", "team_a_score",
                                  "kickoff_time", "finished")} for f in fixtures)], "fixtures")

    stat_cols = ["minutes", "total_points", "goals_scored", "assists", "clean_sheets",
                 "goals_conceded", "saves", "bonus", "bps", "influence", "creativity",
                 "threat", "ict_index", "expected_goals", "expected_assists", "value"]
    rows = []
    for f in (snap / "players").glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        for h in data.get("history", []):
            rows.append({"season": SEASON, "element_id": h["element"], "fixture_id": h["fixture"],
                         "gameweek": h["round"], "opponent_team": h["opponent_team"],
                         "was_home": h["was_home"], **{c: h.get(c) for c in stat_cols}})
    upsert(conn, f"""
        INSERT INTO gameweek_stats (season, element_id, fixture_id, gameweek, opponent_team,
            was_home, {", ".join(stat_cols)})
        VALUES (:season, :element_id, :fixture_id, :gameweek, :opponent_team,
            :was_home, {", ".join(":" + c for c in stat_cols)})
        ON CONFLICT (season, element_id, fixture_id) DO UPDATE SET
            {", ".join(f"{c} = EXCLUDED.{c}" for c in stat_cols)}
    """, rows, "gameweek_stats")