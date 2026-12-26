"""Données fictives locales. Depuis backend : python -m scripts.seed_demo."""
import csv
import os
from collections import Counter
from datetime import datetime, time, timedelta

from sqlalchemy import select

from app.core.clock import now_local
from app.core.config import settings
from app.core.security import hash_password
from app.db.seed_doctors import CSV_PATH, EMAIL_DOMAIN
from app.db.seed_patients import NAMES
from app.db.seed_reviews import REVIEWS
from app.db.session import SessionLocal
from app.models.appointment import Appointment
from app.models.doctor import Doctor, DoctorSchedule
from app.models.review import Review
from app.models.user import User, UserRole
from app.services.review_analysis_service import keyword_themes, sentiment_from_rating

CENTERS = {"Tunis": (36.8065, 10.1815), "Sfax": (34.7406, 10.7603),
           "Sousse": (35.8256, 10.6369)}


def seed(db, today):
    """Une transaction gérée par l'appelant. Aucun mot de passe réinitialisé."""
    result = Counter()

    def account(email, name, role, password):
        user = db.scalar(select(User).where(User.email == email))
        if user:
            if user.role != role or user.name != name or not user.is_active:
                raise ValueError("Compte de démonstration différent ou désactivé.")
            return user
        if not password or len(password) < 8:
            raise ValueError(f"Mot de passe de démo requis pour {role.value} (8 caractères minimum).")
        user = User(name=name, email=email, role=role, password_hash=hash_password(password))
        db.add(user)
        db.flush()
        result[role.value] += 1
        return user

    if not db.scalar(select(User.id).where(User.role == UserRole.ADMIN, User.is_active)):
        if not settings.ADMIN_EMAIL:
            raise ValueError("Configurer ADMIN_EMAIL et ADMIN_PASSWORD.")
        account(settings.ADMIN_EMAIL.lower(), "Administrateur", UserRole.ADMIN, settings.ADMIN_PASSWORD)

    patients = [account(f"patient{i}@gmail.com", name, UserRole.PATIENT,
                        os.getenv("SEED_PATIENT_PASSWORD"))
                for i, name in enumerate(NAMES, 2)]
    doctors = []
    with CSV_PATH.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))[:15]
    if len(rows) != 15:
        raise ValueError("Le CSV doit contenir au moins 15 médecins.")
    for i, row in enumerate(rows):
        user = account(f"doctor{row['doctor_id']}@{EMAIL_DOMAIN}", row["name"],
                       UserRole.DOCTOR, os.getenv("SEED_DOCTOR_PASSWORD"))
        doc = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if doc is None:
            doc = Doctor(user_id=user.id, city=list(CENTERS)[i % 3],
                         specialty=row["specialty"], is_verified=True,
                         consultation_duration_min=int(row["avg_consultation_min"]))
            doc.schedules = [DoctorSchedule(weekday=d, start_time=time(9), end_time=time(17))
                             for d in range(7)]
            db.add(doc)
            db.flush()
        if not doc.is_verified:
            raise ValueError("Médecin en attente de validation.")
        if doc.latitude is None and doc.longitude is None:
            lat, lon = CENTERS[doc.city]
            doc.latitude = lat + (i % 5 - 2) * 0.004
            doc.longitude = lon + (i // 5 - 1) * 0.005
            result["positions"] += 1
        doctors.append(doc)

    # Dates et créneaux déterministes. Ne jamais modifier une consultation existante.
    review_index = 0
    for offset in range(30):
        day = today - timedelta(days=offset)
        available = [(doc, slot) for doc in doctors for slot in doc.schedules
                     if slot.weekday == day.weekday()]
        if not available:
            continue
        for j in range(3 if not offset else 1 + offset % 4):
            doc, slot = available[(day.toordinal() + j) % len(available)]
            patient = patients[(day.toordinal() + j) % len(patients)]
            length = timedelta(minutes=doc.consultation_duration_min)
            end = datetime.combine(day, slot.end_time) - length * j
            start = end - length
            if start < datetime.combine(day, slot.start_time):
                continue
            status = "booked" if offset == 0 else (
                "cancelled" if j == 1 else "no_show" if j == 3 else "completed"
            )
            review = None
            if status == "completed" and review_index < len(REVIEWS):
                review = REVIEWS[review_index]
                review_index += 1
            clash = db.scalar(select(Appointment.id).where(
                Appointment.date == day, Appointment.start_time < end.time(),
                Appointment.end_time > start.time(),
                (Appointment.doctor_id == doc.id) | (Appointment.patient_id == patient.id),
            ))
            if clash:
                continue
            appt = Appointment(doctor_id=doc.id, patient_id=patient.id, date=day,
                               start_time=start.time(), end_time=end.time(), status=status)
            db.add(appt)
            db.flush()
            result[status] += 1
            if review:
                rating, comment, forced = review
                db.add(Review(appointment_id=appt.id, doctor_id=doc.id, patient_id=patient.id,
                              rating=rating, comment=comment, created_at=end,
                              sentiment=forced or sentiment_from_rating(rating),
                              themes=keyword_themes(comment), method="rules"))
                result["reviews"] += 1
    db.flush()
    return dict(result)


if __name__ == "__main__":
    with SessionLocal.begin() as session:
        counts = seed(session, now_local().date())
    print("Ajouts :", counts or "aucun")
