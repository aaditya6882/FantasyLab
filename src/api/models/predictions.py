"""Response schemas for player predictions."""

from pydantic import BaseModel


class PlayerPredictionResponse(BaseModel):
    id: str
    name: str
    club: str
    clubName: str
    position: str
    gameweek: int
    fixture: str
    opponent: str
    homeAway: str
    fixtures: int | None
    expectedPoints: float | None


class PredictionDataResponse(BaseModel):
    season: str
    currentGameweek: int | None = None
    gameweeks: list[int]
    predictions: list[PlayerPredictionResponse]


class RecentAppearanceResponse(BaseModel):
    gameweek: int
    points: float


class PlayerAnalysisResponse(BaseModel):
    season: str
    player: PlayerPredictionResponse
    shirtNumber: int | None
    price: float | None
    expectedStarter: bool | None
    formLast5Average: float | None
    formLast5Total: float | None
    xgPer90: float | None
    xaPer90: float | None
    expectedMinutes: int | None
    minutesLast5: int | None
    goalsLast5: int | None
    expectedGoalsLast5: float | None
    assistsLast5: int | None
    expectedAssistsLast5: float | None
    recentPoints: list[RecentAppearanceResponse]
    upcoming: list[PlayerPredictionResponse]
    blankGameweeks: list[int]
