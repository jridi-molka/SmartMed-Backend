from datetime import date, time

from app.models.review import Review
from tests.helpers import create_doctor, doctor_header, patient_header
from tests.helpers_queue import get_user_id, insert_appointment

PAST_DAY = date(2026, 12, 1)  # une date passée : la consultation a eu lieu


def new_appointment(client, db, doctor, headers, start=time(9, 0), status="completed"):
    """Crée un rendez-vous pour le patient connecté (headers) avec ce médecin."""
    patient_id = get_user_id(client, headers)
    return insert_appointment(db, patient_id, doctor.id, start,
                              day=PAST_DAY, status=status)


def review_url(appt):
    return f"/appointments/{appt.id}/review"


# ---------- Publier un avis ----------

def test_patient_peut_noter_un_rendez_vous_termine(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient)

    r = client.post(review_url(appt),
                    json={"rating": 4, "comment": "  Très à l'écoute  "},
                    headers=patient)

    assert r.status_code == 201
    body = r.json()
    assert body["rating"] == 4
    assert body["comment"] == "Très à l'écoute"   # espaces retirés
    assert body["doctor_id"] == doctor.id
    assert "email" not in body                      # pas de donnée privée


def test_deuxieme_avis_refuse(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient)

    client.post(review_url(appt), json={"rating": 4}, headers=patient)
    r = client.post(review_url(appt), json={"rating": 5}, headers=patient)

    assert r.status_code == 409


def test_rendez_vous_non_termine_refuse(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient, status="booked")

    r = client.post(review_url(appt), json={"rating": 4}, headers=patient)

    assert r.status_code == 409


def test_rendez_vous_d_un_autre_patient_introuvable(client, db):
    doctor = create_doctor(db)
    owner = patient_header(client, email="karim@mail.com")
    other = patient_header(client, email="lina@mail.com")
    appt = new_appointment(client, db, doctor, owner)

    r = client.post(review_url(appt), json={"rating": 4}, headers=other)

    assert r.status_code == 404


def test_note_hors_limites_refusee(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient)

    for bad in (0, 6):
        r = client.post(review_url(appt), json={"rating": bad}, headers=patient)
        assert r.status_code == 422


def test_medecin_ne_peut_pas_noter(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient)

    r = client.post(review_url(appt), json={"rating": 5}, headers=doctor_header(client))

    assert r.status_code == 403


def test_sans_token_refuse(client, db):
    r = client.post("/appointments/1/review", json={"rating": 4})
    assert r.status_code == 401


# ---------- Lire les avis et la note moyenne ----------

def test_medecin_sans_avis(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)

    body = client.get(f"/doctors/{doctor.id}", headers=patient).json()

    assert body["avg_rating"] is None
    assert body["reviews_count"] == 0


def test_moyenne_calculee(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    a1 = new_appointment(client, db, doctor, patient, start=time(9, 0))
    a2 = new_appointment(client, db, doctor, patient, start=time(10, 0))

    client.post(review_url(a1), json={"rating": 4}, headers=patient)
    client.post(review_url(a2), json={"rating": 5}, headers=patient)
    body = client.get(f"/doctors/{doctor.id}", headers=patient).json()

    assert body["avg_rating"] == 4.5
    assert body["reviews_count"] == 2


def test_avis_visible_dans_la_liste(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient)
    client.post(review_url(appt), json={"rating": 5, "comment": "Parfait"}, headers=patient)

    body = client.get(f"/doctors/{doctor.id}/reviews", headers=patient).json()

    assert body["total"] == 1
    assert body["items"][0]["comment"] == "Parfait"


def test_avis_masque_ne_compte_pas(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient)
    client.post(review_url(appt), json={"rating": 1}, headers=patient)

    # On masque l'avis directement en base (plus tard, ce sera l'admin de B)
    review = db.query(Review).filter_by(appointment_id=appt.id).one()
    review.hidden = True
    db.commit()

    reviews = client.get(f"/doctors/{doctor.id}/reviews", headers=patient).json()
    doc = client.get(f"/doctors/{doctor.id}", headers=patient).json()

    assert reviews["total"] == 0
    assert doc["reviews_count"] == 0
    assert doc["avg_rating"] is None


def test_mes_avis(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    appt = new_appointment(client, db, doctor, patient)
    client.post(review_url(appt), json={"rating": 3}, headers=patient)

    body = client.get("/reviews/me", headers=patient).json()

    assert body["total"] == 1
    assert body["items"][0]["rating"] == 3