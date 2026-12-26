"""Recommandation de médecins par score pondéré multi-critères.

Fonction pure : ne lit ni la base ni le réseau. Le backend lui fournit les
informations de chaque médecin (via recommendation_service.py) et reçoit le classement.
"""
from dataclasses import dataclass

# Importance de chaque critère (la somme fait 1)
WEIGHTS = {
    "distance": 0.30,
    "rating": 0.30,
    "availability": 0.25,
    "sentiment": 0.15,
}

PRIOR_REVIEWS = 5          # moyenne bayésienne : nombre d'avis « moyens » ajoutés
DEFAULT_GLOBAL_MEAN = 4.0  # note moyenne utilisée s'il n'y a aucun avis du tout


@dataclass
class Candidate:
    """Ce qu'on sait d'un médecin pour le recommander."""
    doctor_id: int
    distance_km: float | None      # None si on ne connaît pas sa position
    avg_rating: float | None       # None s'il n'a pas d'avis
    reviews_count: int
    positive_ratio: float | None   # part d'avis positifs (0 à 1), None sans avis
    next_slot_days: int | None     # 0 = libre aujourd'hui, 1 = demain... None = rien sous 7 jours


# ---------- Une note entre 0 et 1 pour chaque critère ----------

def bayesian_rating(avg: float | None, count: int, global_mean: float) -> float:
    """Note « corrigée » : peu d'avis = on se rapproche de la moyenne de tous les médecins."""
    if avg is None or count == 0:
        return global_mean
    return (PRIOR_REVIEWS * global_mean + avg * count) / (PRIOR_REVIEWS + count)


def distance_score(distance_km: float | None, radius_km: float) -> float:
    """Tout près = 1, au bord du rayon (ou plus loin) = 0."""
    if distance_km is None:
        return 0.0
    return max(0.0, 1 - distance_km / radius_km)


def rating_score(bayes: float) -> float:
    """5 étoiles = 1, 1 étoile = 0."""
    return (bayes - 1) / 4


def availability_score(next_slot_days: int | None) -> float:
    """Aujourd'hui ou demain = 1, dans la semaine = 0,5, rien sous 7 jours = 0."""
    if next_slot_days is None:
        return 0.0
    if next_slot_days <= 1:
        return 1.0
    return 0.5


def sentiment_score(positive_ratio: float | None) -> float:
    """Part d'avis positifs. Sans avis : 0,5 (on ne sait pas, on reste neutre)."""
    return 0.5 if positive_ratio is None else positive_ratio


# ---------- Le score et les raisons ----------

def score_candidate(c: Candidate, radius_km: float, global_mean: float) -> float:
    """Somme des notes de chaque critère multipliées par leur poids."""
    parts = {
        "distance": distance_score(c.distance_km, radius_km),
        "rating": rating_score(bayesian_rating(c.avg_rating, c.reviews_count, global_mean)),
        "availability": availability_score(c.next_slot_days),
        "sentiment": sentiment_score(c.positive_ratio),
    }
    return round(sum(WEIGHTS[k] * v for k, v in parts.items()), 3)


def reasons(c: Candidate) -> list[str]:
    """Phrases courtes qui expliquent la recommandation au patient (3 au maximum)."""
    out = []
    if c.distance_km is not None:
        out.append(f"à {c.distance_km:.1f} km".replace(".", ","))
    if c.next_slot_days == 0:
        out.append("créneau libre aujourd'hui")
    elif c.next_slot_days == 1:
        out.append("créneau libre demain")
    elif c.next_slot_days is not None:
        out.append("créneau libre cette semaine")
    if c.reviews_count > 0 and c.avg_rating is not None:
        out.append(f"note {c.avg_rating:.1f}/5 ({c.reviews_count} avis)".replace(".", ","))
    else:
        out.append("nouveau médecin")
    return out[:3]


def recommend(candidates: list[Candidate], radius_km: float = 10, limit: int = 10,
              global_mean: float = DEFAULT_GLOBAL_MEAN) -> list[dict]:
    """Classe les médecins du meilleur score au moins bon.

    global_mean : note moyenne de TOUTE la plateforme (fournie par le backend),
    pas seulement des médecins proposés.
    """
    results = [
        {"doctor_id": c.doctor_id,
         "score": score_candidate(c, radius_km, global_mean),
         "reasons": reasons(c)}
        for c in candidates
    ]
    # Meilleur score d'abord ; à égalité, le plus proche
    distance = {c.doctor_id: (c.distance_km if c.distance_km is not None else float("inf"))
                for c in candidates}
    results.sort(key=lambda r: (-r["score"], distance[r["doctor_id"]]))
    return results[:limit]


def fallback_rank(candidates: list[Candidate], limit: int = 10) -> list[dict]:
    """Plan B (et point de comparaison) : tri par note, puis par distance."""
    ordered = sorted(
        candidates,
        key=lambda c: (-(c.avg_rating or 0),
                       c.distance_km if c.distance_km is not None else float("inf")),
    )
    return [{"doctor_id": c.doctor_id, "score": None, "reasons": reasons(c)}
            for c in ordered[:limit]]