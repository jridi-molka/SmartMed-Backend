from datetime import time

from app.models.notification import Notification
from app.models.review import Review
from tests.helpers import create_doctor, patient_header
from tests.test_admin_users import _admin_headers
from tests.test_reviews import new_appointment, review_url


def _make_review(client, db, doctor, patient, start, rating, sentiment):
    """Crée un avis via l'API, puis fixe le sentiment que l'IA aurait trouvé."""
    appt = new_appointment(client, db, doctor, patient, start=start)
    r = client.post(review_url(appt), json={"rating": rating}, headers=patient)
    review = db.get(Review, r.json()["id"])
    review.sentiment = sentiment
    db.commit()
    return r.json()["id"]


def test_patient_cannot_moderate_reviews(client, db):
    patient = patient_header(client)
    assert client.get("/admin/reviews", headers=patient).status_code == 403
    assert (
        client.patch(
            "/admin/reviews/1",
            json={"hidden": True, "reason": "test"},
            headers=patient,
        ).status_code
        == 403
    )


def test_list_puts_contradictions_and_negatives_first(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    normal = _make_review(client, db, doctor, patient, time(9, 0), 5, "positive")
    negative = _make_review(client, db, doctor, patient, time(10, 0), 1, "negative")
    contradiction = _make_review(client, db, doctor, patient, time(11, 0), 5, "negative")

    admin = _admin_headers(client, db)
    body = client.get("/admin/reviews", headers=admin).json()

    assert body["total"] == 3
    assert [r["id"] for r in body["items"]] == [contradiction, negative, normal]
    assert [r["contradiction"] for r in body["items"]] == [True, False, False]


def test_hide_requires_a_reason(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    review_id = _make_review(client, db, doctor, patient, time(9, 0), 1, "negative")
    admin = _admin_headers(client, db)

    r = client.patch(f"/admin/reviews/{review_id}", json={"hidden": True}, headers=admin)
    assert r.status_code == 422
    r = client.patch(
        f"/admin/reviews/{review_id}",
        json={"hidden": True, "reason": "   "},
        headers=admin,
    )
    assert r.status_code == 422


def test_hidden_review_leaves_public_list_and_patient_is_notified(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    review_id = _make_review(client, db, doctor, patient, time(9, 0), 1, "negative")
    admin = _admin_headers(client, db)

    r = client.patch(
        f"/admin/reviews/{review_id}",
        json={"hidden": True, "reason": "Propos injurieux"},
        headers=admin,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["hidden"] is True
    assert body["hidden_reason"] == "Propos injurieux"

    # L'avis n'est plus public et ne compte plus dans la moyenne
    reviews = client.get(f"/doctors/{doctor.id}/reviews", headers=patient).json()
    doc = client.get(f"/doctors/{doctor.id}", headers=patient).json()
    assert reviews["total"] == 0
    assert doc["reviews_count"] == 0
    assert doc["avg_rating"] is None

    # Le patient a reçu une notification
    count = db.query(Notification).filter_by(
        user_id=body["patient_id"], type="review_hidden"
    ).count()
    assert count == 1

    # Masquer une deuxième fois ne renvoie pas une deuxième notification
    client.patch(
        f"/admin/reviews/{review_id}",
        json={"hidden": True, "reason": "Propos injurieux"},
        headers=admin,
    )
    count = db.query(Notification).filter_by(
        user_id=body["patient_id"], type="review_hidden"
    ).count()
    assert count == 1


def test_review_can_be_shown_again(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    review_id = _make_review(client, db, doctor, patient, time(9, 0), 1, "negative")
    admin = _admin_headers(client, db)
    client.patch(
        f"/admin/reviews/{review_id}",
        json={"hidden": True, "reason": "Erreur"},
        headers=admin,
    )

    r = client.patch(
        f"/admin/reviews/{review_id}", json={"hidden": False}, headers=admin
    )
    assert r.status_code == 200
    assert r.json()["hidden"] is False
    assert r.json()["hidden_reason"] is None

    reviews = client.get(f"/doctors/{doctor.id}/reviews", headers=patient).json()
    assert reviews["total"] == 1


def test_filter_by_hidden(client, db):
    doctor = create_doctor(db)
    patient = patient_header(client)
    first = _make_review(client, db, doctor, patient, time(9, 0), 1, "negative")
    _make_review(client, db, doctor, patient, time(10, 0), 5, "positive")
    admin = _admin_headers(client, db)
    client.patch(
        f"/admin/reviews/{first}",
        json={"hidden": True, "reason": "Spam"},
        headers=admin,
    )

    hidden = client.get("/admin/reviews?hidden=true", headers=admin).json()
    visible = client.get("/admin/reviews?hidden=false", headers=admin).json()
    assert hidden["total"] == 1 and hidden["items"][0]["id"] == first
    assert visible["total"] == 1


def test_unknown_review_returns_404(client, db):
    admin = _admin_headers(client, db)
    r = client.patch(
        "/admin/reviews/99999",
        json={"hidden": True, "reason": "test"},
        headers=admin,
    )
    assert r.status_code == 404