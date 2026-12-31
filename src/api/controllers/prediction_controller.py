"""Controller functions for prediction requests."""

from fastapi import HTTPException

from src.api.models.predictions import PlayerAnalysisResponse, PredictionDataResponse
from src.api.services.prediction_service import PredictionService


def list_predictions(
    season: str | None = None,
    service: PredictionService | None = None,
) -> PredictionDataResponse:
    result = (service or PredictionService()).get_predictions(season)
    if not result.season:
        if season is not None:
            raise HTTPException(status_code=404, detail=f"No predictions found for season {season}.")
        raise HTTPException(status_code=503, detail="No prediction artifacts are available.")
    return result


def get_player_analysis(
    player_code: int,
    gameweek: int | None = None,
    service: PredictionService | None = None,
) -> PlayerAnalysisResponse:
    result = (service or PredictionService()).get_player_analysis(player_code, gameweek)
    if result is None:
        raise HTTPException(status_code=404, detail="Player forecast or player history was not found.")
    return result
