import sys
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import now_local
from app.models.doctor import Doctor
from app.models.queue_entry import QueueEntry

AI_DIR = Path(__file__).resolve().parents[3] / "AI"
if str(AI_DIR) not in sys.path:
    sys.path.append(str(AI_DIR))

# Le cerveau du modèle d'attente (créé par AI/waiting_time/train_model.py)
from waiting_time.predict import MODEL_PATH as WAIT_MODEL_PATH

MIN_DONE_FOR_MEASURE = 3
DELAY_WINDOW_DAYS = 30
MAX_WAIT_MIN = 240


def call_model(patients_before, avg_consultation_min, hour_of_day,
               day_of_week, doctor_avg_delay_min):
    """Appelle le vrai modèle IA. S'il n'est pas entraîné, on lève une erreur
    pour que estimate_wait utilise la formule et l'écrive honnêtement."""
    if not WAIT_MODEL_PATH.exists():
        raise FileNotFoundError("wait model not trained")
    from waiting_time.predict import predict_wait_time_ml
    return predict_wait_time_ml(
        patients_before=patients_before,
        avg_consultation_min=avg_consultation_min,
        hour_of_day=hour_of_day,
        day_of_week=day_of_week,
        doctor_avg_delay_min=doctor_avg_delay_min,
        strict=True,
    )


def round_to_5(minutes: float) -> int:
    return int((minutes + 2.5) // 5 * 5)


def wait_features(db: Session, doctor: Doctor, patients_before: int, now: datetime):
    """Variables disponibles à l’instant du pointage, y compris en relecture."""
    avg = measured_avg_duration(db, doctor, now.date(), before=now) or doctor.consultation_duration_min
    return {
        "patients_before": patients_before,
        "avg_consultation_min": avg,
        "hour_of_day": now.hour,
        "day_of_week": now.weekday(),
        "doctor_avg_delay_min": doctor_avg_delay(db, doctor, avg, now),
    }


def formula_minutes(db, doctor, now, patients_before, avg):
    spent = min(current_elapsed(db, doctor, now), avg) if patients_before >= 1 else 0.0
    return round_to_5(max(0.0, patients_before * avg - spent))


def measured_avg_duration(db: Session, doctor: Doctor, today, *, before=None) -> float | None:
    before = before or now_local()
    rows = db.execute(
        select(QueueEntry.started_at, QueueEntry.ended_at).where(
            QueueEntry.doctor_id == doctor.id,
            QueueEntry.date == today,
            QueueEntry.status == "done",
            QueueEntry.ended_at <= before,
        )
    ).all()
    durations = [(r.ended_at - r.started_at).total_seconds() / 60
                 for r in rows if r.started_at and r.ended_at]
    if len(durations) < MIN_DONE_FOR_MEASURE:
        return None
    return sum(durations) / len(durations)


def robust_delay_mean(delays: list[float]) -> float:
    """Limit extreme residuals without dropping consultations from the history."""
    if len(delays) < 3:
        return mean(delays) if delays else 0.0
    center = median(delays)
    mad = median(abs(value - center) for value in delays)
    # Three scaled median absolute deviations, at least one 5-minute step.
    radius = max(5.0, 3 * 1.4826 * mad)
    low, high = center - radius, center + radius
    return mean(min(high, max(low, value)) for value in delays)


def doctor_avg_delay(db: Session, doctor: Doctor, avg: float, now: datetime) -> float:
    since = now.date() - timedelta(days=DELAY_WINDOW_DAYS)
    rows = db.execute(
        select(QueueEntry.checked_in_at, QueueEntry.started_at,
               QueueEntry.patients_before)
        .where(QueueEntry.doctor_id == doctor.id,
               QueueEntry.date >= since,
               QueueEntry.started_at < now,
               QueueEntry.started_at >= QueueEntry.checked_in_at,
               QueueEntry.patients_before.is_not(None))
    ).all()
    delays = [
        (r.started_at - r.checked_in_at).total_seconds() / 60 - r.patients_before * avg
        for r in rows
    ]
    return robust_delay_mean(delays)


def current_elapsed(db: Session, doctor: Doctor, now: datetime) -> float:
    started = db.scalar(
        select(QueueEntry.started_at).where(
            QueueEntry.doctor_id == doctor.id,
            QueueEntry.date == now.date(),
            QueueEntry.started_at < now,
            (QueueEntry.ended_at > now) | (
                QueueEntry.ended_at.is_(None) & (QueueEntry.status == "in_consultation")
            ),
        ).order_by(QueueEntry.started_at.desc()).limit(1)
    )
    if started is None:
        return 0.0
    return max(0.0, (now - started).total_seconds() / 60)


def estimate_wait_comparison(
    db: Session,
    doctor: Doctor,
    patients_before: int,
    now: datetime | None = None,
) -> tuple[int | None, int]:

    now = now or now_local()

    avg = (
        measured_avg_duration(db, doctor, now.date())
        or doctor.consultation_duration_min
    )

    delay = doctor_avg_delay(db, doctor, avg, now)

    spent = (
        min(current_elapsed(db, doctor, now), avg)
        if patients_before >= 1
        else 0.0
    )

    # Prédiction par la formule classique
    baseline = max(0.0, patients_before * avg - spent)
    formula_minutes = round_to_5(baseline)

    # Prédiction par le modèle IA
    try:
        minutes = call_model(
            patients_before=patients_before,
            avg_consultation_min=avg,
            hour_of_day=now.hour,
            day_of_week=now.weekday(),
            doctor_avg_delay_min=delay,
        )

        if not 0 <= minutes <= MAX_WAIT_MIN:
            raise ValueError("prediction out of range")

        model_minutes = round_to_5(minutes)

    except Exception:
        model_minutes = None

    return model_minutes, formula_minutes


def estimate_wait(
    db: Session,
    doctor: Doctor,
    patients_before: int,
    now: datetime | None = None,
) -> tuple[int, str]:

    model_minutes, formula_minutes = estimate_wait_comparison(
        db, doctor, patients_before, now
    )

    if model_minutes is not None:
        return model_minutes, "model"

    return formula_minutes, "formula"