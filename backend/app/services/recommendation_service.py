"""Pont entre le backend et la recommandation de médecins (avec plan B)."""
import logging
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import now_local
from app.models.appointment import Appointment
from app.models.doctor import DoctorSchedule
from app.models.review import Review
from app.schemas.doctor import DoctorOut
from app.schemas.recommendation import RecommendationItem, RecommendationListOut
from app.services import doctor_service
from app.services.slot_service import generate_slots

logger = logging.getLogger(__name__)

# Même méthode que les autres ponts : le dossier AI en premier dans la recherche
AI_DIR = Path(__file__).resolve().parents[3] / "AI"
if str(AI_DIR) not in sys.path:
    sys.path.insert(0, str(AI_DIR))

MAX_CANDIDATES = 50      # au plus 50 médecins examinés
LOOKAHEAD_DAYS = 7       # on cherche un créneau libre sur 7 jours
DEFAULT_GLOBAL_MEAN = 4.0


# ---------- Les informations de chaque médecin ----------

def _positive_ratios(db: Session, ids: list[int]) -> dict[int, float]:
    """Part d'avis positifs (trouvés par l'IA des avis) pour chaque médecin."""
    rows = db.execute(
        select(
            Review.doctor_id,
            func.count(Review.id),
            func.count(Review.id).filter(Review.sentiment == "positive"),
        )
        .where(Review.doctor_id.in_(ids), Review.hidden.is_(False))
        .group_by(Review.doctor_id)
    ).all()
    return {doctor_id: positive / total for doctor_id, total, positive in rows if total}


def _next_slot_days(db: Session, doctors: list[DoctorOut], now: datetime) -> dict[int, int | None]:
    """Dans combien de jours chaque médecin a un créneau libre (None : rien sous 7 jours)."""
    ids = [d.id for d in doctors]
    today = now.date()
    last_day = today + timedelta(days=LOOKAHEAD_DAYS)

    # 1 requête : tous les horaires des candidats
    schedules = defaultdict(list)  # (doctor_id, jour de la semaine) -> [(début, fin)]
    for s in db.scalars(select(DoctorSchedule).where(DoctorSchedule.doctor_id.in_(ids))):
        schedules[(s.doctor_id, s.weekday)].append((s.start_time, s.end_time))

    # 1 requête : tous les créneaux déjà réservés sur les 7 prochains jours
    booked = defaultdict(set)  # (doctor_id, date) -> {heures de début}
    for doctor_id, day, start in db.execute(
        select(Appointment.doctor_id, Appointment.date, Appointment.start_time)
        .where(Appointment.doctor_id.in_(ids),
               Appointment.date.between(today, last_day),
               Appointment.status == "booked")
    ):
        booked[(doctor_id, day)].add(start)

    # Le calcul, en Python, avec la fonction du Sprint 3
    result = {}
    for d in doctors:
        result[d.id] = None
        for k in range(LOOKAHEAD_DAYS + 1):
            day = today + timedelta(days=k)
            ranges = sorted(schedules.get((d.id, day.weekday()), []))
            if not ranges:
                continue
            slots = generate_slots(ranges, d.consultation_duration_min,
                                   booked.get((d.id, day), set()), now, day)
            if any(s["available"] for s in slots):
                result[d.id] = k
                break
    return result


def _global_mean(db: Session) -> float:
    """Note moyenne de toute la plateforme (pour la moyenne bayésienne)."""
    mean = db.scalar(select(func.avg(Review.rating)).where(Review.hidden.is_(False)))
    return float(mean) if mean is not None else DEFAULT_GLOBAL_MEAN


# ---------- Le score (IA) et le plan B ----------

def _rank_with_score(db: Session, doctors: list[DoctorOut], radius_km: float,
                     limit: int) -> list[RecommendationItem]:
    from recommendation.score import Candidate, recommend   # sans « AI. » devant

    ids = [d.id for d in doctors]
    ratios = _positive_ratios(db, ids)
    next_days = _next_slot_days(db, doctors, now_local())

    candidates = [
        Candidate(
            doctor_id=d.id,
            distance_km=d.distance_km,
            avg_rating=d.avg_rating,
            reviews_count=d.reviews_count,
            positive_ratio=ratios.get(d.id),
            next_slot_days=next_days.get(d.id),
        )
        for d in doctors
    ]
    ranked = recommend(candidates, radius_km=radius_km, limit=limit,
                       global_mean=_global_mean(db))

    by_id = {d.id: d for d in doctors}
    return [RecommendationItem(doctor=by_id[r["doctor_id"]], score=r["score"],
                               reasons=r["reasons"])
            for r in ranked]


def _rank_fallback(doctors: list[DoctorOut], limit: int) -> list[RecommendationItem]:
    """Plan B, écrit dans le backend : marche même si le dossier AI est introuvable."""
    ordered = sorted(doctors, key=lambda d: (-(d.avg_rating or 0), d.distance_km or 0))
    items = []
    for d in ordered[:limit]:
        reasons = [f"à {d.distance_km:.1f} km".replace(".", ",")]
        if d.avg_rating is not None:
            reasons.append(f"note {d.avg_rating:.1f}/5 ({d.reviews_count} avis)".replace(".", ","))
        items.append(RecommendationItem(doctor=d, score=None, reasons=reasons))
    return items


def recommend_doctors(db: Session, lat: float, lon: float, radius_km: float = 10,
                      specialty: str | None = None, limit: int = 10) -> RecommendationListOut:
    """Les meilleurs médecins pour ce patient, avec leurs raisons."""
    # Les candidats : proches, validés, actifs (réutilise la recherche par distance)
    doctors = doctor_service.nearby_doctors(
        db, lat, lon, radius_km, specialty, 0, MAX_CANDIDATES
    ).items
    if not doctors:
        return RecommendationListOut(items=[], method="score")

    try:
        return RecommendationListOut(
            items=_rank_with_score(db, doctors, radius_km, limit), method="score")
    except Exception:
        logger.warning("Score de recommandation indisponible, plan B utilisé", exc_info=True)
        return RecommendationListOut(items=_rank_fallback(doctors, limit), method="fallback")