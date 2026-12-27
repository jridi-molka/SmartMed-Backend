from datetime import date, datetime, time, timedelta

import pytest

from app.core.security import hash_password
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.queue_entry import QueueEntry
from app.models.review import Review
from app.models.user import User, UserRole

URL = "/admin/stats"
PERIOD = {"from": "2026-12-01", "to": "2026-12-02"}


def login(client, db, role):
    user = User(name="Test", email=f"{role.value}@example.com", role=role,
                password_hash=hash_password("test-stats"))
    db.add(user)
    db.commit()
    response = client.post("/auth/login", json={"email": user.email, "password": "test-stats"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client, db):
    return login(client, db, UserRole.ADMIN)


def test_stats_requires_login(client):
    assert client.get(URL, params=PERIOD).status_code == 401


@pytest.mark.parametrize("role", [UserRole.PATIENT, UserRole.DOCTOR])
def test_stats_forbidden(client, db, role):
    headers = login(client, db, role)
    assert client.get(URL, params=PERIOD, headers=headers).status_code == 403


def test_invalid_period(client, admin):
    for params in ({"from": "2026-12-03", "to": PERIOD["to"]},
                   {"from": "invalid", "to": PERIOD["to"]}, {"from": PERIOD["from"]}):
        assert client.get(URL, params=params, headers=admin).status_code == 422


def test_empty_day(client, admin):
    day = PERIOD["from"]
    r = client.get(URL, params={"from": day, "to": day}, headers=admin)
    assert r.status_code == 200
    data = r.json()
    assert data["wait_prediction"] == {"pairs": 0, "mae_model": None, "mae_formula": None}
    assert data["avg_rating"] is None
    assert data["no_show_rate"] == 0
    assert data["appointments_per_day"] == data["top_specialties"] == []


def test_stats_known_values(client, db, admin):
    patient = User(name="Patient", email="p@example.com", role=UserRole.PATIENT, password_hash="x")
    doctors = []
    db.add(patient)
    for i, specialty in enumerate(["Cardiologie", "Dermatologie"]):
        user = User(name="Doc", email=f"d{i}@example.com", role=UserRole.DOCTOR, password_hash="x")
        db.add(user)
        db.flush()
        doctor = Doctor(user_id=user.id, specialty=specialty)
        db.add(doctor)
        doctors.append(doctor)
    db.flush()

    def add(day, hour, status, doc=0, prediction=None, rating=None, hidden=False):
        when = date(2026, 12, day)
        ids = dict(patient_id=patient.id, doctor_id=doctors[doc].id)
        appt = Appointment(**ids, date=when, start_time=time(hour), end_time=time(hour, 30),
                           status=status)
        db.add(appt)
        db.flush()
        if rating is not None:
            db.add(Review(**ids, appointment_id=appt.id, rating=rating, hidden=hidden))
        if prediction:
            actual, model, formula = prediction
            arrival = datetime.combine(when, time(hour))
            start = arrival + timedelta(minutes=actual) if actual is not None else None
            db.add(QueueEntry(**ids, appointment_id=appt.id, date=when, checked_in_at=arrival,
                              started_at=start, model_wait_min=model, formula_wait_min=formula))

    # Erreurs absolues du modèle : 2 et 5 min. Formule : 10 et 4 min.
    add(1, 8, "completed", prediction=(20, 18, 30), rating=5)
    add(2, 9, "completed", 1, (30, 35, 26), rating=3)
    add(2, 10, "completed", prediction=(10, None, 60), rating=1, hidden=True)
    add(1, 11, "booked", prediction=(None, 15, 20))
    add(1, 12, "no_show", 1)
    add(2, 13, "cancelled")
    add(3, 14, "completed", prediction=(60, 0, 0), rating=1)
    db.commit()

    r = client.get(URL, params=PERIOD, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "users_by_role": {"patient": 1, "doctor": 2, "admin": 1},
        "appointments_by_status": {"completed": 3, "booked": 1, "no_show": 1, "cancelled": 1},
        "no_show_rate": 0.25,
        "avg_rating": 4,
        "wait_prediction": {"pairs": 2, "mae_model": 3.5, "mae_formula": 7},
        "appointments_per_day": [{"date": PERIOD["from"], "count": 3},
                                 {"date": PERIOD["to"], "count": 3}],
        "top_specialties": [{"specialty": "Cardiologie", "count": 4},
                            {"specialty": "Dermatologie", "count": 2}],
    }


@pytest.mark.parametrize("model_wait, expected", [(25, 25), (None, 10)])
def test_check_in_stores_comparable_waits(client, db, monkeypatch, model_wait, expected):
    from tests.helpers import create_doctor
    from tests.helpers_queue import get_user_id, insert_appointment

    now = datetime(2026, 12, 1, 8, 50)
    monkeypatch.setattr("app.services.queue_service.now_local", lambda: now)

    def predict(**kwargs):
        if model_wait is None:
            raise FileNotFoundError("model unavailable")
        return model_wait

    monkeypatch.setattr("app.services.wait_time_service.call_model", predict)
    doctor = create_doctor(db)
    headers = login(client, db, UserRole.PATIENT)
    appt = insert_appointment(
        db, get_user_id(client, headers), doctor.id, time(9), day=now.date()
    )
    response = client.post(
        "/queue/check-in", json={"appointment_id": appt.id}, headers=headers
    )
    assert response.status_code == 201, response.text
    entry = db.query(QueueEntry).filter_by(appointment_id=appt.id).one()
    assert entry.model_wait_min == model_wait
    # Arrivée dix minutes avant le rendez-vous, personne devant.
    assert entry.formula_wait_min == 10
    assert entry.predicted_wait_min == expected
