"""Load model, roster, fixture, and player-history data for forecasts."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
import joblib
import pandas as pd
from sqlalchemy import create_engine, text

PROJECT_ROOT = Path(__file__).resolve().parents[3]
MODELS_DIR = PROJECT_ROOT / "models"
RAW_DIR = PROJECT_ROOT / "data" / "raw"


class PredictionRepository:
    def __init__(self, models_dir: Path = MODELS_DIR, raw_dir: Path = RAW_DIR):
        self.models_dir = models_dir
        self.raw_dir = raw_dir

    def current_season(self) -> str | None:
        metadata_path = self.models_dir / "current_model.json"
        if metadata_path.is_file():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            season = metadata.get("target_season")
            if season:
                return str(season)
        seasons = sorted(
            path.stem.removeprefix("predictions_")
            for path in self.models_dir.glob("predictions_*.csv")
        )
        return seasons[-1] if seasons else None

    def load_model(self):
        model_path = self.models_dir / "points_model.joblib"
        if not model_path.is_file():
            return None
        return joblib.load(model_path)

    def load_players(self, season: str) -> pd.DataFrame:
        path = self.raw_dir / season / "players_raw.csv"
        if not path.is_file():
            return pd.DataFrame()
        columns = [
            "id", "code", "web_name", "first_name", "second_name", "element_type",
            "team", "removed", "squad_number", "now_cost",
        ]
        return pd.read_csv(path, usecols=lambda column: column in columns)

    def load_teams(self, season: str) -> pd.DataFrame:
        path = self.raw_dir / season / "teams.csv"
        if not path.is_file():
            return pd.DataFrame()
        return pd.read_csv(path, usecols=["id", "short_name", "name"])

    def _db_engine(self):
        if self.raw_dir != RAW_DIR:
            return None
        load_dotenv(PROJECT_ROOT / ".env")
        db_url = os.environ.get("DATABASE_URL", "").strip()
        return create_engine(db_url) if db_url else None

    def load_history(self, season: str) -> pd.DataFrame:
        engine = self._db_engine()
        if engine is not None:
            try:
                query = text("""
                    SELECT
                        gs.element_id AS element,
                        gs.fixture_id AS fixture,
                        f.kickoff_time,
                        gs.gameweek AS round,
                        gs.minutes,
                        gs.total_points,
                        gs.expected_goals,
                        gs.expected_assists,
                        gs.goals_scored,
                        gs.assists,
                        CASE WHEN gs.minutes >= 60 THEN 1 ELSE 0 END AS starts
                    FROM gameweek_stats gs
                    LEFT JOIN fixtures f
                        ON f.season = gs.season AND f.id = gs.fixture_id
                    WHERE gs.season = :season
                """)
                with engine.connect() as conn:
                    history = pd.read_sql(query, conn, params={"season": season})
                if not history.empty:
                    for col in (
                        "element", "fixture", "round", "minutes", "total_points",
                        "expected_goals", "expected_assists", "goals_scored", "assists", "starts",
                    ):
                        history[col] = pd.to_numeric(history[col], errors="coerce")
                    history["kickoff_time"] = pd.to_datetime(
                        history["kickoff_time"], utc=True, errors="coerce"
                    )
                    return history
            finally:
                engine.dispose()

        path = self.raw_dir / season / "gws" / "merged_gw.csv"
        if not path.is_file():
            return pd.DataFrame()
        columns = {
            "element", "fixture", "kickoff_time", "round", "minutes", "total_points",
            "expected_goals", "expected_assists", "goals_scored", "assists", "starts",
        }
        history = pd.read_csv(path, usecols=lambda column: column in columns, low_memory=False)
        for column in columns - {"kickoff_time"}:
            if column in history:
                history[column] = pd.to_numeric(history[column], errors="coerce")
        history["kickoff_time"] = pd.to_datetime(
            history.get("kickoff_time"), utc=True, errors="coerce"
        )
        return history

    def load_upcoming_fixtures(self, season: str, limit: int) -> pd.DataFrame:
        path = self.raw_dir / season / "fixtures.csv"
        if not path.is_file():
            return pd.DataFrame()
        fixtures = pd.read_csv(path, low_memory=False)
        required = {"event", "team_h", "team_a", "kickoff_time"}
        if not required.issubset(fixtures.columns):
            return pd.DataFrame()
        fixtures["event"] = pd.to_numeric(fixtures["event"], errors="coerce")
        fixtures["kickoff_time"] = pd.to_datetime(
            fixtures["kickoff_time"], utc=True, errors="coerce"
        )
        now = pd.Timestamp.now(tz="UTC")
        upcoming = fixtures.dropna(subset=["event", "team_h", "team_a", "kickoff_time"])
        upcoming = upcoming[upcoming["kickoff_time"] >= now].copy()
        gameweeks = sorted(upcoming["event"].astype(int).unique())[:limit]
        return upcoming[upcoming["event"].astype(int).isin(gameweeks)].copy()

