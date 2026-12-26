from datetime import time

from app.models.queue_entry import QueueEntry
from app.models.notification import Notification
from tests.helpers import create_doctor, doctor_header
from tests.helpers_queue import get_user_id, insert_appointment
from tests.test_queue_doctor import call_next
from tests.test_queue_patient import check_in


def _patient_in_queue(client, db, doctor, name, email, start):
    """Crée un patient avec un RDV d'aujourd'hui, le met en file, renvoie (user_id, headers)."""
    client.post(
        "/auth/register", json={"name": name, "email": email, "password": "123456"}
    )
    login = client.post("/auth/login", json={"email": email, "password": "123456"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    user_id = get_user_id(client, headers)
    appt = insert_appointment(db, user_id, doctor.id, start)
    check_in(client, appt.id, headers)
    return user_id, headers


def _count(db, user_id, type_):
    return (
        db.query(Notification).filter_by(user_id=user_id, type=type_).count()
    )


def test_first_patient_gets_soon_notification_only_once(client, db):
    doctor = create_doctor(db)
    sarra, _ = _patient_in_queue(client, db, doctor, "Sarra", "sarra@mail.com", time(9, 0))
    assert _count(db, sarra, "queue_soon") == 1

    # Un autre patient arrive : la file est revérifiée, mais Sarra n'est pas re-notifiée.
    _patient_in_queue(client, db, doctor, "Karim", "karim@mail.com", time(9, 20))
    assert _count(db, sarra, "queue_soon") == 1


def test_called_patient_is_notified_once(client, db):
    doctor = create_doctor(db)
    sarra, _ = _patient_in_queue(client, db, doctor, "Sarra", "sarra@mail.com", time(9, 0))
    karim, _ = _patient_in_queue(client, db, doctor, "Karim", "karim@mail.com", time(9, 20))
    dh = doctor_header(client)

    call_next(client, dh)  # appelle Sarra (RDV 09:00)
    assert _count(db, sarra, "queue_called") == 1
    assert _count(db, karim, "queue_called") == 0

    call_next(client, dh)  # appelle Karim
    assert _count(db, karim, "queue_called") == 1
    assert _count(db, sarra, "queue_called") == 1  # pas de doublon pour Sarra


def test_patient_far_in_the_queue_is_not_notified_yet(client, db):
    doctor = create_doctor(db)
    users = [
        _patient_in_queue(client, db, doctor, f"Patient{i}", f"p{i}@mail.com", time(9 + i // 3, (i % 3) * 20))[0]
        for i in range(4)
    ]

    # Les trois premiers ont 0, 1 et 2 patients devant eux : "bientôt".
    for user_id in users[:3]:
        assert _count(db, user_id, "queue_soon") == 1
    # Le quatrième en a 3 devant lui (et plus de 15 minutes d'attente) : rien pour l'instant.
    assert _count(db, users[3], "queue_soon") == 0


def test_notification_failure_does_not_break_the_queue(client, db, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("panne de test")

    monkeypatch.setattr("app.services.queue_notification_service.check_queue", broken)
    doctor = create_doctor(db)
    client.post(
        "/auth/register",
        json={"name": "Sarra", "email": "sarra@mail.com", "password": "123456"},
    )
    login = client.post("/auth/login", json={"email": "sarra@mail.com", "password": "123456"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    appt = insert_appointment(db, get_user_id(client, headers), doctor.id, time(9, 0))

    r = check_in(client, appt.id, headers)
    assert r.status_code == 201  # la file répond normalement malgré la panne

def test_next_patient_is_notified_when_the_queue_moves(client, db):
    doctor = create_doctor(db)
    users = [
        _patient_in_queue(
            client, db, doctor, f"Patient{i}", f"p{i}@mail.com",
            time(9 + i // 3, (i % 3) * 20),
        )[0]
        for i in range(4)
    ]
    assert _count(db, users[3], "queue_soon") == 0  # trop loin pour l'instant

    fourth = db.query(QueueEntry).filter_by(patient_id=users[3]).one()
    initial = (fourth.patients_before, fourth.predicted_wait_min)
    assert initial[0] == 3
    dh = doctor_header(client)
    entry_id = call_next(client, dh).json()["id"]  # le médecin appelle le premier
    client.post(f"/queue/{entry_id}/start", headers=dh)
    client.post(f"/queue/{entry_id}/finish", headers=dh)  # il a terminé : la file avance

    # Le quatrième n'a plus que 2 patients devant lui : il est prévenu, une fois.
    assert _count(db, users[3], "queue_soon") == 1
    db.refresh(fourth)
    assert (fourth.patients_before, fourth.predicted_wait_min) == initial
    notification = db.query(Notification).filter_by(user_id=users[3], type="queue_soon").one()
    assert "2 patients" in notification.body
    assert "actualiser" in notification.body
