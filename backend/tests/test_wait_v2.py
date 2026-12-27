from datetime import datetime, time, timedelta

import pandas as pd
import pytest

from app.models.queue_entry import QueueEntry
from app.services import wait_time_service as wait
from tests.helpers import create_doctor
from tests.helpers_queue import insert_appointment
from waiting_time import predict
from waiting_time.export_real import COLUMNS, extract
from waiting_time.train_model import FEATURES, TARGET
from waiting_time.train_v2 import evaluate, split_real, wins


def test_export_uses_only_information_known_on_arrival(db):
    doctor = create_doctor(db, duration=20)
    day = datetime(2026, 12, 21)
    for i in range(4):
        appt = insert_appointment(db, doctor.user_id, doctor.id, time(9 + i),
                                  day.date(), status="completed")
        at = day.replace(hour=9 + i)
        db.add(QueueEntry(
            appointment_id=appt.id, doctor_id=doctor.id, patient_id=doctor.user_id,
            date=day.date(), status="done", checked_in_at=at,
            started_at=at + timedelta(minutes=5), ended_at=at + timedelta(minutes=15),
            patients_before=0, predicted_wait_min=5,
        ))
        db.commit()
    data = extract(db)
    assert data[TARGET].tolist() == [5] * 4
    assert data.source.tolist() == ["real"] * 4
    assert data.doctor_avg_delay_min.tolist() == [0, 5, 5, 5]
    assert data.avg_consultation_min.tolist() == [20, 20, 20, 10]
    assert not {"patient_id", "doctor_id", "arrival", "finished"}.intersection(COLUMNS)


def test_holdout_separates_ties_and_excludes_unfinished_training_rows():
    rows = pd.DataFrame({"arrival": [1, 2, 3, 4, 4], "finished": [2, 3, 5, 6, 7]})
    train, test = split_real(rows)
    assert train.arrival.tolist() == [1, 2]
    assert test.arrival.tolist() == [4, 4]


def test_comparison_with_same_floor_and_rounding():
    class Fixed:
        def __init__(self, values):
            self.values = values

        def predict(self, frame):
            return self.values

    data = pd.DataFrame([{**dict.fromkeys(FEATURES, 0), TARGET: actual,
                          "floor_min": floor, "formula_min": formula}
                         for actual, floor, formula in [(20, 15, 30), (30, 0, 10)]])
    scores = evaluate(data, {"model": Fixed([0, 20]), "features": FEATURES},
                      {"model": Fixed([18, 33]), "features": FEATURES})
    assert scores == {"formula": 15, "v1": 7.5, "v2": 2.5}
    assert wins(scores)
    assert not wins({"v1": 5, "v2": 5})
    assert not wins({"v1": 4, "v2": 6})
    assert not wins(evaluate(data.iloc[:0], None, None))


def test_missing_model_does_not_count_as_ml(monkeypatch):
    monkeypatch.setattr(predict, "_bundle", False)
    with pytest.raises(RuntimeError):
        predict.predict_wait_time_ml(2, 20, 9, 1, 0, strict=True)
    assert wait.round_to_5(18) == 20

@pytest.mark.parametrize("values, expected", [
    ([], 0), ([10], 10), ([2, 10], 6), ([1, 3, 5, 7], 4),
    ([5, 5, 5, 165], 6.25), ([5, 5, 5, -165], 3.75),
])
def test_robust_delay_mean(values, expected):
    assert wait.robust_delay_mean(values) == pytest.approx(expected)


def test_extreme_delay_has_bounded_influence():
    history = [2.22, 23.35, 3.19, 1.5]
    assert wait.robust_delay_mean(history + [161]) < 10
    assert wait.robust_delay_mean(history + [161]) == wait.robust_delay_mean(history + [900])
