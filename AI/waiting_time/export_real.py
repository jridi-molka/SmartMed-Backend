"""Export B5 sans identifiant. Lancer depuis backend avec son environnement."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT / "backend", ROOT / "AI"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import pandas as pd
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.queue_entry import QueueEntry
from app.services import wait_time_service as wait
from app.services.queue_service import wait_with_appointment
from waiting_time.train_model import FEATURES, TARGET

COLUMNS = FEATURES + [TARGET, "source", "formula_min", "floor_min"]
OUTPUT = ROOT / "AI" / "data" / "local" / "waiting_real.csv"


def extract(db):
    """Les deux horodatages de découpage restent en mémoire."""
    stmt = (
        select(QueueEntry, Doctor, Appointment.start_time)
        .join(Doctor, Doctor.id == QueueEntry.doctor_id)
        .join(Appointment, Appointment.id == QueueEntry.appointment_id)
        .where(
            Appointment.status == "completed",
            QueueEntry.status == "done",
            QueueEntry.patients_before >= 0,
            QueueEntry.predicted_wait_min.is_not(None),
            QueueEntry.started_at >= QueueEntry.checked_in_at,
            QueueEntry.ended_at >= QueueEntry.started_at,
        )
        .order_by(QueueEntry.checked_in_at, QueueEntry.id)
    )
    rows = []
    for entry, doctor, start in db.execute(stmt):
        at = entry.checked_in_at
        features = wait.wait_features(db, doctor, entry.patients_before, at)
        formula = wait.formula_minutes(
            db, doctor, at, entry.patients_before, features["avg_consultation_min"]
        )
        floor = wait_with_appointment(0, entry.date, start, at)
        rows.append({
            **features,
            TARGET: (entry.started_at - at).total_seconds() / 60,
            "source": "real",
            "formula_min": max(floor, formula),
            "floor_min": floor,
            "arrival": at,
            "finished": entry.ended_at,
        })
    return pd.DataFrame(rows, columns=COLUMNS + ["arrival", "finished"])


def export():
    with SessionLocal() as db:
        real = extract(db)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    real[COLUMNS].to_csv(OUTPUT, index=False)
    print(f"Consultations exploitables : {len(real)}")
    return real


if __name__ == "__main__":
    export()
