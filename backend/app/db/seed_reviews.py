"""Crée des avis de démonstration (rendez-vous terminés + avis analysés).

Utilisation (depuis le dossier backend) :
    python -m app.db.seed_reviews

Prérequis : des patients (patient1, patient2...) et des médecins en base.
Le script peut être relancé sans danger : un avis déjà présent n'est pas recréé.
"""
import sys
from datetime import date, time, timedelta

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.review import Review
from app.models.user import User, UserRole
from app.services import review_analysis_service

PAST_DAY = date(2026, 12, 1)  # une date passée : les consultations ont eu lieu

# (note, commentaire, sentiment forcé ou None)
REVIEWS = [
    (5, "Très à l'écoute, médecin compétent et rassurant.", None),
    (4, "Accueil chaleureux et consultation très claire.", None),
    (5, "Excellent médecin, je le recommande vivement.", None),
    (1, "Attente beaucoup trop longue et médecin pressé.", None),
    (2, "Prix trop élevé pour une consultation très courte.", None),
    (1, "Accueil désagréable à la réception.", None),
    (3, "Consultation correcte, sans plus.", None),
    (4, "Cabinet propre et rendez-vous respecté.", None),
    # Deux cas de démonstration où le sentiment contredit la note :
    # ils servent à montrer le badge "À vérifier" dans la modération.
    (5, "Attente interminable et personnel désagréable.", "negative"),
    (1, "Médecin très compétent et à l'écoute, merci.", "positive"),
]


def seed(db) -> int:
    patients = db.scalars(
        select(User).where(User.role == UserRole.PATIENT).order_by(User.id).limit(6)
    ).all()
    doctors = db.scalars(select(Doctor).order_by(Doctor.id).limit(5)).all()
    if not patients or not doctors:
        sys.exit("Il faut au moins un patient et un médecin en base.")

    created = 0
    for i, (rating, comment, forced) in enumerate(REVIEWS):
        patient = patients[i % len(patients)]
        doctor = doctors[i % len(doctors)]
        day = PAST_DAY - timedelta(days=i)
        start = time(9, 0)

        appt = db.scalar(
            select(Appointment).where(
                Appointment.patient_id == patient.id,
                Appointment.doctor_id == doctor.id,
                Appointment.date == day,
                Appointment.start_time == start,
            )
        )
        if appt is None:
            appt = Appointment(
                patient_id=patient.id,
                doctor_id=doctor.id,
                date=day,
                start_time=start,
                end_time=time(9, 30),
                status="completed",
            )
            db.add(appt)
            db.flush()  # donne un id au rendez-vous

        if db.scalar(select(Review).where(Review.appointment_id == appt.id)):
            continue  # avis déjà créé

        analysis = review_analysis_service.analyze(comment, rating)
        db.add(
            Review(
                patient_id=patient.id,
                doctor_id=doctor.id,
                appointment_id=appt.id,
                rating=rating,
                comment=comment,
                sentiment=forced or analysis["sentiment"],
                sentiment_score=analysis["score"],
                themes=analysis["themes"],
                method=analysis["method"],
            )
        )
        created += 1
    db.commit()
    return created


def main():
    with SessionLocal() as db:
        created = seed(db)
    print(f"{created} avis créé(s)")


if __name__ == "__main__":
    main()