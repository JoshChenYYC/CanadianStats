from fastapi import APIRouter, Depends, HTTPException, status

from app.models.score import (
    ScoreBenchmarksResponse,
    ScoreRentLocationsResponse,
    ScoreRequest,
    ScoreResponse,
    ScoreSourcesResponse,
)
from app.services.score_service import BenchmarkLoadError, ScoreService, get_score_service

router = APIRouter()


def get_ready_score_service() -> ScoreService:
    try:
        return get_score_service()
    except BenchmarkLoadError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/calculate", response_model=ScoreResponse)
async def calculate_score(request: ScoreRequest, score_service: ScoreService = Depends(get_ready_score_service)):
    """Calculate a benchmark-based finance scorecard result."""
    try:
        return score_service.calculate_score(request)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/sources", response_model=ScoreSourcesResponse)
async def get_score_sources(score_service: ScoreService = Depends(get_ready_score_service)):
    """Return benchmark source metadata used by the score engine."""
    return score_service.get_sources()


@router.get("/benchmarks", response_model=ScoreBenchmarksResponse)
async def get_score_benchmarks(score_service: ScoreService = Depends(get_ready_score_service)):
    """Return public benchmark values used by the stats dashboard."""
    return score_service.get_benchmarks()


@router.get("/rent-locations", response_model=ScoreRentLocationsResponse)
async def get_rent_locations(score_service: ScoreService = Depends(get_ready_score_service)):
    """Return available city and metro rent benchmarks by province."""
    return ScoreRentLocationsResponse(locations_by_province=score_service.get_rent_locations())
