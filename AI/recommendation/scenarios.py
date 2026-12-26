"""Scénarios écrits à la main : le classement attendu par un humain.

Compare le score pondéré (recommend) au tri simple (fallback_rank).
Lancer depuis le dossier AI :  python recommendation/scenarios.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recommendation.score import Candidate, fallback_rank, recommend  # noqa: E402

C = Candidate  # (id, distance_km, avg_rating, reviews_count, positive_ratio, next_slot_days)

SCENARIOS = [
    {
        "titre": "Un seul avis à 5/5 contre 40 avis à 4,7/5",
        "medecins": [C(1, 3.0, 5.0, 1, 1.0, 1), C(2, 3.0, 4.7, 40, 0.9, 1)],
        "attendu": 2,
        "pourquoi": "un seul avis ne suffit pas à faire confiance à une note parfaite",
    },
    {
        "titre": "Excellent mais complet contre très bien et libre demain",
        "medecins": [C(1, 2.0, 4.9, 30, 0.95, None), C(2, 2.0, 4.5, 30, 0.85, 1)],
        "attendu": 2,
        "pourquoi": "un médecin sans créneau avant longtemps ne peut pas aider le patient",
    },
    {
        "titre": "Tout près mais mal noté contre plus loin et très bien noté",
        "medecins": [C(1, 0.5, 2.5, 25, 0.2, 1), C(2, 6.0, 4.7, 25, 0.9, 1)],
        "attendu": 2,
        "pourquoi": "quelques kilomètres valent la peine pour un médecin bien meilleur",
    },
    {
        "titre": "Même note, l'un à 1 km, l'autre à 9 km",
        "medecins": [C(1, 9.0, 4.5, 20, 0.85, 1), C(2, 1.0, 4.5, 20, 0.85, 1)],
        "attendu": 2,
        "pourquoi": "à qualité égale, le plus proche est le plus pratique",
    },
    {
        "titre": "Nouveau médecin libre aujourd'hui contre médecin moyen complet",
        "medecins": [C(1, 2.0, 3.6, 15, 0.5, None), C(2, 2.0, None, 0, None, 0)],
        "attendu": 2,
        "pourquoi": "un nouveau médecin disponible ne doit pas être écrasé faute d'avis",
    },
]


def main():
    ok_score = ok_tri = 0
    for s in SCENARIOS:
        premier_score = recommend(s["medecins"])[0]["doctor_id"]
        premier_tri = fallback_rank(s["medecins"])[0]["doctor_id"]
        bon_score = premier_score == s["attendu"]
        bon_tri = premier_tri == s["attendu"]
        ok_score += bon_score
        ok_tri += bon_tri
        print(f"- {s['titre']}")
        print(f"    attendu : médecin {s['attendu']} ({s['pourquoi']})")
        print(f"    score pondéré : médecin {premier_score} {'OK' if bon_score else 'XX'}")
        print(f"    tri simple    : médecin {premier_tri} {'OK' if bon_tri else 'XX'}")
    n = len(SCENARIOS)
    print(f"\nScore pondéré : {ok_score}/{n} scénarios respectés")
    print(f"Tri simple    : {ok_tri}/{n} scénarios respectés")


if __name__ == "__main__":
    main()