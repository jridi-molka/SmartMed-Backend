from pydantic import BaseModel

from app.schemas.doctor import DoctorOut


class RecommendationItem(BaseModel):
    doctor: DoctorOut
    score: float | None      # None si le plan B a été utilisé
    reasons: list[str]       # ex. ["à 1,4 km", "créneau libre demain", "note 4,6/5 (18 avis)"]


class RecommendationListOut(BaseModel):
    items: list[RecommendationItem]
    method: str              # "score" (score pondéré) ou "fallback" (tri par note puis distance)