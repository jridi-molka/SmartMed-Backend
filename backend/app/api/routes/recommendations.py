from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_role          # adapte aux chemins de ton projet
from app.db.session import get_db
from app.models.user import User
from app.schemas.recommendation import RecommendationListOut
from app.services import recommendation_service

router = APIRouter(tags=["recommendations"])


@router.get("/recommendations", response_model=RecommendationListOut)
def get_recommendations(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    specialty: str | None = None,
    radius_km: float = Query(10, gt=0, le=50),
    limit: int = Query(10, ge=1, le=20),
    db: Session = Depends(get_db),
    user: User = Depends(require_role("patient")),
):
    return recommendation_service.recommend_doctors(db, lat, lon, radius_km, specialty, limit)