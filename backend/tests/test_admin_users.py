from app.db.create_admin import create_admin

ADMIN = {"email": "admin@mail.com", "password": "motdepasse1"}


def _headers(client, email, password):
    r = client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _admin_headers(client, db):
    create_admin(db, ADMIN["email"], ADMIN["password"])
    return _headers(client, ADMIN["email"], ADMIN["password"])


def _register(client, name, email):
    r = client.post(
        "/auth/register", json={"name": name, "email": email, "password": "123456"}
    )
    return r.json()["id"]


def test_patient_cannot_use_admin_routes(client):
    _register(client, "Sarra", "sarra@mail.com")
    h = _headers(client, "sarra@mail.com", "123456")
    assert client.get("/admin/users", headers=h).status_code == 403
    assert client.patch(
        "/admin/users/1", json={"is_active": False}, headers=h
    ).status_code == 403


def test_admin_lists_users_without_password_hash(client, db):
    h = _admin_headers(client, db)
    _register(client, "Sarra", "sarra@mail.com")
    _register(client, "Amine", "amine@mail.com")

    r = client.get("/admin/users", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3
    assert "password_hash" not in body["items"][0]
    assert "email" in body["items"][0]


def test_admin_search_and_filters(client, db):
    h = _admin_headers(client, db)
    _register(client, "Sarra", "sarra@mail.com")
    _register(client, "Amine", "amine@mail.com")

    r = client.get("/admin/users?q=sarra", headers=h)
    assert [u["email"] for u in r.json()["items"]] == ["sarra@mail.com"]

    r = client.get("/admin/users?role=admin", headers=h)
    assert r.json()["total"] == 1

    r = client.get("/admin/users?is_active=false", headers=h)
    assert r.json()["total"] == 0


def test_admin_list_limit_is_capped(client, db):
    h = _admin_headers(client, db)
    assert client.get("/admin/users?limit=51", headers=h).status_code == 422
    assert client.get("/admin/users?role=nimporte", headers=h).status_code == 422


def test_admin_disables_a_user_who_can_no_longer_login(client, db):
    h = _admin_headers(client, db)
    user_id = _register(client, "Sarra", "sarra@mail.com")

    r = client.patch(f"/admin/users/{user_id}", json={"is_active": False}, headers=h)
    assert r.status_code == 200
    assert r.json()["is_active"] is False

    login = client.post(
        "/auth/login", json={"email": "sarra@mail.com", "password": "123456"}
    )
    assert login.status_code == 403


def test_admin_cannot_disable_himself(client, db):
    h = _admin_headers(client, db)
    me = client.get("/users/me", headers=h).json()
    r = client.patch(f"/admin/users/{me['id']}", json={"is_active": False}, headers=h)
    assert r.status_code == 409


def test_admin_update_unknown_user_is_404(client, db):
    h = _admin_headers(client, db)
    r = client.patch("/admin/users/9999", json={"is_active": False}, headers=h)
    assert r.status_code == 404