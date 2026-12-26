import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.appointment import Appointment
from app.models.notification import Notification
from app.models.queue_entry import QueueEntry
from app.services import queue_service

logger = logging.getLogger(__name__)

SOON_MAX_PATIENTS = 2  # "bientôt" : 2 patients ou moins avant moi
SOON_MAX_MINUTES = 15  # ou 15 minutes d'attente ou moins


def _add_notification(db: Session, entry: QueueEntry, type_: str, title: str, body: str):
    db.add(
        Notification(
            user_id=entry.patient_id,
            type=type_,
            title=title,
            body=body,
            data={"queue_entry_id": entry.id},
        )
    )


def _soon_body(patients_before: int, minutes: int) -> str:
    if patients_before == 0:
        return f"Vous êtes le prochain. Attente estimée : environ {minutes} min."
    s = "s" if patients_before > 1 else ""
    return (
        f"Il reste {patients_before} patient{s} avant vous. "
        f"Attente estimée : environ {minutes} min."
    )


def check_queue(db: Session, entry_id: int) -> None:
    """Regarde toute la file du médecin et envoie ce qui n'a pas encore été envoyé."""
    reference = db.get(QueueEntry, entry_id)
    if reference is None:
        return

    entries = db.scalars(
        select(QueueEntry)
        .join(Appointment, Appointment.id == QueueEntry.appointment_id)
        .where(
            QueueEntry.doctor_id == reference.doctor_id,
            QueueEntry.date == reference.date,
        )
        .order_by(Appointment.start_time, QueueEntry.checked_in_at)
    ).all()

    now = queue_service.now_local()
    for entry in entries:
        if entry.status == "called" and entry.notified_called_at is None:
            _add_notification(
                db, entry, "queue_called", "C'est votre tour",
                "Le médecin vous appelle : présentez-vous au cabinet.",
            )
            entry.notified_called_at = now
        elif entry.status == "waiting" and entry.notified_soon_at is None:
            snap = queue_service.queue_snapshot(db, entry)
            minutes = snap["estimated_wait_minutes"]
            before = snap["patients_before"]
            if before <= SOON_MAX_PATIENTS or minutes <= SOON_MAX_MINUTES:
                _add_notification(
                    db, entry, "queue_soon", "Bientôt votre tour",
                    f"{snap['updated_at']:%H:%M} - " + _soon_body(before, minutes)
                    + " Consultez la file pour actualiser l'estimation.",
                )
                entry.notified_soon_at = now
    db.commit()


def check_queue_notifications(entry_id: int) -> None:
    """Tâche de fond. Elle ne doit JAMAIS faire échouer la requête qui la lance."""
    try:
        with SessionLocal() as db:
            check_queue(db, entry_id)
    except Exception:
        logger.exception("Queue notification check failed (entry %s)", entry_id)