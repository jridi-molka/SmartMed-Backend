from app.models.queue_entry import QueueEntry
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.review import Review


def get_admin_stats(
    db: Session,
    date_from: date,
    date_to: date,
) -> dict:

    # 1. Nombre d'utilisateurs par rôle
    users_by_role = {role.value: 0 for role in UserRole}

    users_rows = db.execute(
        select(User.role, func.count(User.id))
        .group_by(User.role)
    ).all()

    for role, count in users_rows:
        users_by_role[role.value] = count

    # Filtre de période inclusif
    period = Appointment.date.between(date_from, date_to)

    # 2. Rendez-vous par statut
    appointments_by_status = {
        "booked": 0,
        "completed": 0,
        "cancelled": 0,
        "no_show": 0,
    }

    status_rows = db.execute(
        select(Appointment.status, func.count(Appointment.id))
        .where(period)
        .group_by(Appointment.status)
    ).all()

    for status, count in status_rows:
        appointments_by_status[status] = count

    # 3. Taux d'absence
    completed = appointments_by_status["completed"]
    no_show = appointments_by_status["no_show"]

    total_expected = completed + no_show

    no_show_rate = (
        round(no_show / total_expected, 4)
        if total_expected > 0
        else 0.0
    )

    # 4. Rendez-vous par jour
    daily_rows = db.execute(
        select(Appointment.date, func.count(Appointment.id))
        .where(period)
        .group_by(Appointment.date)
        .order_by(Appointment.date)
    ).all()

    appointments_per_day = [
        {"date": day, "count": count}
        for day, count in daily_rows
    ]

    # 5. Spécialités les plus demandées
    specialty_count = func.count(Appointment.id)

    specialty_rows = db.execute(
        select(Doctor.specialty, specialty_count)
        .select_from(Appointment)
        .join(Doctor, Doctor.id == Appointment.doctor_id)
        .where(period)
        .group_by(Doctor.specialty)
        .order_by(specialty_count.desc(), Doctor.specialty)
        .limit(5)
    ).all()

    top_specialties = [
        {"specialty": specialty, "count": count}
        for specialty, count in specialty_rows
    ]

    # 6. Note moyenne des avis visibles
    avg_rating = db.scalar(
        select(func.avg(Review.rating))
        .join(
            Appointment,
            Appointment.id == Review.appointment_id,
        )
        .where(
            period,
            Review.hidden.is_(False),
        )
    )
    # 7. Comparaison des prédictions d'attente (MAE)
    actual_wait = (
        func.extract(
            "epoch",
            QueueEntry.started_at - QueueEntry.checked_in_at,
        ) / 60.0
    )

    prediction_stats = db.execute(
        select(
            func.count(QueueEntry.id).label("pairs"),
            func.avg(
                func.abs(actual_wait - QueueEntry.model_wait_min)
            ).label("mae_model"),
            func.avg(
                func.abs(actual_wait - QueueEntry.formula_wait_min)
            ).label("mae_formula"),
        )
        .where(
            QueueEntry.date.between(date_from, date_to),
            QueueEntry.started_at.is_not(None),
            QueueEntry.checked_in_at.is_not(None),
            QueueEntry.model_wait_min.is_not(None),
            QueueEntry.formula_wait_min.is_not(None),
            QueueEntry.started_at >= QueueEntry.checked_in_at,
        )
    ).one()

    return {
        "users_by_role": users_by_role,
        "appointments_by_status": appointments_by_status,
        "no_show_rate": no_show_rate,
        "avg_rating": (
            round(float(avg_rating), 2)
            if avg_rating is not None
            else None
        ),
        "appointments_per_day": appointments_per_day,
        "top_specialties": top_specialties,
        "wait_prediction": {
            "pairs": prediction_stats.pairs,
            "mae_model": (
                round(float(prediction_stats.mae_model), 2)
                if prediction_stats.mae_model is not None
                else None
            ),
            "mae_formula": (
                round(float(prediction_stats.mae_formula), 2)
                if prediction_stats.mae_formula is not None
                else None
            ),
        },
    }
