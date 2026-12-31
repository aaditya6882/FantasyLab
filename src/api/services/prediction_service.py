"""Build forecasts for the next five upcoming gameweeks."""

from __future__ import annotations

import pandas as pd

from src.api.models.predictions import (
    PlayerAnalysisResponse,
    PredictionDataResponse,
    PlayerPredictionResponse,
    RecentAppearanceResponse,
)
from src.api.repositories.prediction_repository import PredictionRepository

FORECAST_FEATURES = [
    "round", "was_home", "is_dgw", "points_mean_5",
    "minutes_mean_5", "xg_mean_5", "xa_mean_5",
]
POSITION_NAMES = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


class PredictionService:
    def __init__(self, repository: PredictionRepository | None = None):
        self.repository = repository or PredictionRepository()

    def get_predictions(self, season: str | None = None) -> PredictionDataResponse:
        active_season = self.repository.current_season()
        if active_season is None:
            return PredictionDataResponse(season="", gameweeks=[], predictions=[])
        if season is not None and season != active_season:
            return PredictionDataResponse(season="", gameweeks=[], predictions=[])

        model = self.repository.load_model()
        players = self.repository.load_players(active_season)
        teams = self.repository.load_teams(active_season)
        history = self.repository.load_history(active_season)
        fixtures = self.repository.load_upcoming_fixtures(active_season, limit=5)
        if model is None or players.empty or teams.empty:
            return PredictionDataResponse(season="", gameweeks=[], predictions=[])
        if fixtures.empty:
            return PredictionDataResponse(season=active_season, gameweeks=[], predictions=[])

        for frame, columns in (
            (players, ("id", "code", "element_type", "team")),
            (teams, ("id", "short_name")),
        ):
            for column in columns:
                frame[column] = pd.to_numeric(frame[column], errors="coerce") if column != "short_name" else frame[column]
        players = players.dropna(subset=["id", "code", "element_type", "team"]).copy()
        if "removed" in players:
            removed = players["removed"].astype(str).str.lower().isin({"true", "1"})
            players = players.loc[~removed].copy()

        team_names = {
            int(row.id): str(row.short_name)
            for row in teams.dropna(subset=["id", "short_name"]).itertuples(index=False)
        }
        team_full_names = {
            int(row.id): str(row.name)
            for row in teams.dropna(subset=["id", "name"]).itertuples(index=False)
        } if "name" in teams else team_names
        team_players = {
            int(team_id): group
            for team_id, group in players.groupby(players["team"].astype(int), sort=False)
        }
        history_by_element = self._player_history(history)
        forecast_records: list[PlayerPredictionResponse] = []

        for gameweek, gw_fixtures in fixtures.groupby(fixtures["event"].astype(int), sort=True):
            fixture_predictions: dict[int, list[tuple[float, str, str, str]]] = {}
            input_rows = []
            row_meta = []
            team_fixture_counts: dict[int, int] = {}
            for fixture in gw_fixtures.itertuples(index=False):
                home_id, away_id = int(fixture.team_h), int(fixture.team_a)
                team_fixture_counts[home_id] = team_fixture_counts.get(home_id, 0) + 1
                team_fixture_counts[away_id] = team_fixture_counts.get(away_id, 0) + 1

            for fixture in gw_fixtures.itertuples(index=False):
                event = int(gameweek)
                home_id, away_id = int(fixture.team_h), int(fixture.team_a)
                for team_id, opponent_id, is_home in (
                    (home_id, away_id, True), (away_id, home_id, False),
                ):
                    opponent = team_names.get(opponent_id, f"Team {opponent_id}")
                    own_name = team_names.get(team_id, f"Team {team_id}")
                    fixture_label = (
                        f"{own_name} vs {opponent}" if is_home else f"{opponent} vs {own_name}"
                    )
                    opponent_label = f"{opponent} ({'H' if is_home else 'A'})"
                    for player in team_players.get(team_id, players.iloc[0:0]).itertuples(index=False):
                        element_id = int(player.id)
                        recent = history_by_element.get(element_id, {})
                        input_rows.append({
                            "round": event,
                            "was_home": int(is_home),
                            "is_dgw": int(team_fixture_counts.get(team_id, 0) > 1),
                            "points_mean_5": recent.get("total_points"),
                            "minutes_mean_5": recent.get("minutes"),
                            "xg_mean_5": recent.get("expected_goals"),
                            "xa_mean_5": recent.get("expected_assists"),
                        })
                        row_meta.append((player, team_id, fixture_label, opponent_label, 'H' if is_home else 'A'))

            if not input_rows:
                continue
            predictions = model.predict(pd.DataFrame(input_rows, columns=FORECAST_FEATURES))
            for (player, team_id, fixture_label, opponent_label, venue), prediction in zip(row_meta, predictions):
                code = int(player.code)
                value = max(0.0, float(prediction))
                fixture_predictions.setdefault(code, []).append((value, fixture_label, opponent_label, venue))

            for code, per_fixture in fixture_predictions.items():
                player_row = players.loc[players["code"].astype(int).eq(code)].iloc[0]
                expected = sum(value for value, _, _, _ in per_fixture)
                count = len(per_fixture)
                element_type = int(player_row["element_type"])
                display_name = str(player_row.get("web_name", "")).strip()
                if not display_name or display_name == "nan":
                    display_name = " ".join(
                        str(player_row.get(field, "")).strip()
                        for field in ("first_name", "second_name")
                        if str(player_row.get(field, "")).strip() not in {"", "nan"}
                    )
                forecast_records.append(PlayerPredictionResponse(
                    id=str(code),
                    name=display_name,
                    club=team_names.get(int(player_row["team"]), "—"),
                    clubName=team_full_names.get(int(player_row["team"]), "Unknown club"),
                    position=POSITION_NAMES.get(element_type, "UNK"),
                    gameweek=int(gameweek),
                    fixture="; ".join(label for _, label, _, _ in per_fixture),
                    opponent="; ".join(label for _, _, label, _ in per_fixture),
                    homeAway="; ".join(venue for _, _, _, venue in per_fixture),
                    fixtures=count,
                    expectedPoints=expected,
                ))

        available_gameweeks = sorted({item.gameweek for item in forecast_records})
        max_hist_gw = pd.to_numeric(history["round"], errors="coerce").max() if not history.empty and "round" in history else None
        current_gw = int(max_hist_gw) + 1 if pd.notna(max_hist_gw) else (available_gameweeks[0] - 1 if available_gameweeks else None)
        return PredictionDataResponse(
            season=active_season,
            currentGameweek=current_gw,
            gameweeks=available_gameweeks,
            predictions=forecast_records,
        )

    def get_player_analysis(
        self, player_code: int, gameweek: int | None = None
    ) -> PlayerAnalysisResponse | None:
        data = self.get_predictions()
        matching = [item for item in data.predictions if item.id == str(player_code)]
        if not matching:
            return None
        selected = next(
            (item for item in matching if item.gameweek == gameweek), matching[0]
        )
        upcoming = [item for item in matching if item.gameweek >= selected.gameweek][:4]
        upcoming_rounds = {item.gameweek for item in upcoming}
        last_upcoming = upcoming[-1].gameweek if upcoming else selected.gameweek
        blank_gameweeks = [
            event for event in data.gameweeks
            if selected.gameweek <= event <= last_upcoming and event not in upcoming_rounds
        ]

        players = self.repository.load_players(data.season)
        if players.empty or "code" not in players:
            return None
        player_rows = players[pd.to_numeric(players["code"], errors="coerce").eq(player_code)]
        if player_rows.empty:
            return None
        player_row = player_rows.iloc[0]
        history = self.repository.load_history(data.season)
        history["element"] = pd.to_numeric(history["element"], errors="coerce")
        player_history = history[history["element"].eq(float(player_row["id"]))].copy()
        if "minutes" in player_history:
            player_history = player_history[pd.to_numeric(player_history["minutes"], errors="coerce").gt(0)]
        if "kickoff_time" in player_history:
            player_history = player_history[
                player_history["kickoff_time"].lt(pd.Timestamp.now(tz="UTC"))
            ].sort_values(["kickoff_time", "fixture"])
        else:
            player_history = player_history.sort_values(["round", "fixture"])
        recent = player_history.tail(5)
        appearances = len(recent)
        minutes = _sum_numeric(recent, "minutes")
        points_total = _sum_numeric(recent, "total_points")
        goals_total = _sum_numeric(recent, "goals_scored")
        assists_total = _sum_numeric(recent, "assists")
        expected_goals = _sum_numeric(recent, "expected_goals")
        expected_assists = _sum_numeric(recent, "expected_assists")
        starts = _sum_numeric(recent, "starts")
        recent_points = [
            RecentAppearanceResponse(gameweek=int(row.round), points=float(row.total_points))
            for row in recent.dropna(subset=["round", "total_points"]).itertuples(index=False)
        ]
        starter = None if appearances == 0 or starts is None else starts >= max(1, appearances / 2)
        numeric_price = pd.to_numeric(pd.Series([player_row.get("now_cost")]), errors="coerce").iloc[0]
        numeric_shirt = pd.to_numeric(pd.Series([player_row.get("squad_number")]), errors="coerce").iloc[0]
        return PlayerAnalysisResponse(
            season=data.season,
            player=selected,
            shirtNumber=None if pd.isna(numeric_shirt) else int(numeric_shirt),
            price=None if pd.isna(numeric_price) else round(float(numeric_price) / 10.0, 1),
            expectedStarter=starter,
            formLast5Average=None if appearances == 0 or points_total is None else points_total / appearances,
            formLast5Total=points_total,
            xgPer90=_per_90(expected_goals, minutes),
            xaPer90=_per_90(expected_assists, minutes),
            expectedMinutes=None if appearances == 0 or minutes is None else round(minutes / appearances),
            minutesLast5=minutes,
            goalsLast5=goals_total,
            expectedGoalsLast5=expected_goals,
            assistsLast5=assists_total,
            expectedAssistsLast5=expected_assists,
            recentPoints=recent_points,
            upcoming=upcoming,
            blankGameweeks=blank_gameweeks,
        )

    @staticmethod
    def _player_history(history: pd.DataFrame) -> dict[int, dict[str, float | None]]:
        if history.empty or "element" not in history:
            return {}
        history = history.copy()
        history["element"] = pd.to_numeric(history["element"], errors="coerce")
        if "kickoff_time" in history:
            now = pd.Timestamp.now(tz="UTC")
            history = history[history["kickoff_time"].lt(now)]
            order = [column for column in ("kickoff_time", "fixture") if column in history]
        else:
            order = [column for column in ("round", "fixture") if column in history]
        history = history.dropna(subset=["element"]).sort_values(order)
        result = {}
        for element, group in history.groupby("element", sort=False):
            recent = group.tail(5)
            result[int(element)] = {
                column: (
                    float(pd.to_numeric(recent[column], errors="coerce").mean())
                    if column in recent and pd.to_numeric(recent[column], errors="coerce").notna().any()
                    else None
                )
                for column in ("total_points", "minutes", "expected_goals", "expected_assists")
            }
        return result


def _sum_numeric(frame: pd.DataFrame, column: str) -> float | None:
    if column not in frame:
        return None
    values = pd.to_numeric(frame[column], errors="coerce")
    return None if values.notna().sum() == 0 else float(values.sum())


def _per_90(value: float | None, minutes: float | None) -> float | None:
    if value is None or minutes is None or minutes <= 0:
        return None
    return value / minutes * 90.0
