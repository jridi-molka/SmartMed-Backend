from app.db.create_admin import create_admin

ADMIN = {"email": "admin@mail.com", "password": "motdepasse1"}
DOCTOR = {
    "name": "Dr Karim",
    "email": "karim@mail.com",
    "password": "motdepasse1",
    "specialty": "Cardiologue",
    "city": "Tunis",
}


def _headers(client, email, password):
    r = client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _admin_headers(client, db):
    create_admin(db, ADMIN["email"], ADMIN["password"])
    return _headers(client, ADMIN["email"], ADMIN["password"])


def test_patient_cannot_create_doctor(client):
    client.post(
        "/auth/register",
        json={"name": "Sarra", "email": "sarra@mail.com", "password": "123456"},
    )
    h = _headers(client, "sarra@mail.com", "123456")
    assert client.post("/admin/doctors", json=DOCTOR, headers=h).status_code == 403


def test_admin_creates_a_validated_doctor_who_can_log_in(client, db):
    h = _admin_headers(client, db)
    r = client.post("/admin/doctors", json=DOCTOR, headers=h)
    assert r.status_code == 201
    body = r.json()
    assert body["is_verified"] is True
    assert body["is_active"] is True
    assert "password" not in body and "password_hash" not in body

    # le médecin se connecte et retrouve son profil
    dh = _headers(client, DOCTOR["email"], DOCTOR["password"])
    me = client.get("/doctors/me", headers=dh)
    assert me.status_code == 200
    assert me.json()["specialty"] == "Cardiologue"


def test_admin_create_doctor_duplicate_email_is_409(client, db):
    h = _admin_headers(client, db)
    assert client.post("/admin/doctors", json=DOCTOR, headers=h).status_code == 201
    assert client.post("/admin/doctors", json=DOCTOR, headers=h).status_code == 409


def test_admin_create_doctor_validates_input(client, db):
    h = _admin_headers(client, db)
    bad = {**DOCTOR, "consultation_duration_min": 3}
    assert client.post("/admin/doctors", json=bad, headers=h).status_code == 422
    short = {**DOCTOR, "password": "abc"}
    assert client.post("/admin/doctors", json=short, headers=h).status_code == 422


def test_admin_can_unverify_and_list_pending_doctors(client, db):
    h = _admin_headers(client, db)
    doctor_id = client.post("/admin/doctors", json=DOCTOR, headers=h).json()["id"]

    r = client.patch(
        f"/admin/doctors/{doctor_id}", json={"is_verified": False}, headers=h
    )
    assert r.status_code == 200
    assert r.json()["is_verified"] is False

    pending = client.get("/admin/doctors?verified=false", headers=h).json()
    assert [d["id"] for d in pending["items"]] == [doctor_id]
    assert client.get("/admin/doctors?verified=true", headers=h).json()["total"] == 0


def test_admin_verify_unknown_doctor_is_404(client, db):
    h = _admin_headers(client, db)
    r = client.patch("/admin/doctors/9999", json={"is_verified": True}, headers=h)
    assert r.status_code == 404