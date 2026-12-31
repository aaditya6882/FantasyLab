"""Routes for player predictions."""

from fastapi import APIRouter, Query

from src.api.controllers.prediction_controller import get_player_analysis, list_predictions
from src.api.models.predictions import PlayerAnalysisResponse, PredictionDataResponse

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("", response_model=PredictionDataResponse)
def get_predictions(
    season: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
) -> PredictionDataResponse:
    return list_predictions(season)


@router.get("/players/{player_code}", response_model=PlayerAnalysisResponse)
def get_player_analysis_details(
    player_code: int,
    gameweek: int | None = Query(default=None, ge=1, le=38),
) -> PlayerAnalysisResponse:
    return get_player_analysis(player_code, gameweek)
