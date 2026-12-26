from app.models.notification import DeviceToken
from app.services import notification_service

TOKEN = "fcm-token-de-test-1234567890"
def _headers(client, email, password):
    r = client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _register(client, name, email):
    r = client.post(
        "/auth/register", json={"name": name, "email": email, "password": "123456"}
    )
    return r.json()["id"]


def _user(client, name, email):
    user_id = _register(client, name, email)
    return user_id, _headers(client, email, "123456")


def _notify(db, user_id, title="Titre"):
    return notification_service.create_notification(
        db, user_id, "test", title, "Message", {"k": 1}
    )


def test_notification_routes_require_login(client):
    assert client.get("/notifications/me").status_code == 401
    assert client.get("/notifications/me/unread-count").status_code == 401
    assert (
        client.post("/devices", json={"token": TOKEN, "platform": "android"}).status_code
        == 401
    )


def test_user_sees_only_own_notifications_newest_first(client, db):
    sarra_id, sarra = _user(client, "Sarra", "sarra@mail.com")
    amine_id, amine = _user(client, "Amine", "amine@mail.com")
    _notify(db, sarra_id, "Première")
    _notify(db, sarra_id, "Deuxième")
    _notify(db, amine_id, "Pour Amine")

    mine = client.get("/notifications/me", headers=sarra).json()
    assert mine["total"] == 2
    ids = [n["id"] for n in mine["items"]]
    assert ids == sorted(ids, reverse=True)  # la plus récente d'abord
    assert client.get("/notifications/me", headers=amine).json()["total"] == 1
    assert (
        client.get("/notifications/me/unread-count", headers=sarra).json()["count"]
        == 2
    )


def test_mark_read_updates_badge_and_unread_filter(client, db):
    sarra_id, sarra = _user(client, "Sarra", "sarra@mail.com")
    first = _notify(db, sarra_id, "Première")
    _notify(db, sarra_id, "Deuxième")

    r = client.post(f"/notifications/{first.id}/read", headers=sarra)
    assert r.status_code == 200
    assert r.json()["read_at"] is not None

    unread = client.get("/notifications/me?unread_only=true", headers=sarra).json()
    assert unread["total"] == 1
    assert (
        client.get("/notifications/me/unread-count", headers=sarra).json()["count"]
        == 1
    )


def test_cannot_read_someone_elses_notification(client, db):
    sarra_id, sarra = _user(client, "Sarra", "sarra@mail.com")
    _, amine = _user(client, "Amine", "amine@mail.com")
    notification = _notify(db, sarra_id)

    r = client.post(f"/notifications/{notification.id}/read", headers=amine)
    assert r.status_code == 404
    # La notification de Sarra est restée non lue
    assert (
        client.get("/notifications/me/unread-count", headers=sarra).json()["count"]
        == 1
    )


def test_read_all(client, db):
    sarra_id, sarra = _user(client, "Sarra", "sarra@mail.com")
    for i in range(3):
        _notify(db, sarra_id, f"N{i}")

    r = client.post("/notifications/read-all", headers=sarra)
    assert r.status_code == 200
    assert r.json()["count"] == 3
    assert (
        client.get("/notifications/me/unread-count", headers=sarra).json()["count"]
        == 0
    )


def test_register_and_unregister_device(client, db):
    _, sarra = _user(client, "Sarra", "sarra@mail.com")
    body = {"token": TOKEN, "platform": "android"}

    assert client.post("/devices", json=body, headers=sarra).status_code == 201
    # Enregistrer deux fois le même téléphone ne crée pas de doublon
    assert client.post("/devices", json=body, headers=sarra).status_code == 201
    assert db.query(DeviceToken).filter_by(token=TOKEN).count() == 1

    assert client.delete(f"/devices/{TOKEN}", headers=sarra).status_code == 204
    assert db.query(DeviceToken).filter_by(token=TOKEN).count() == 0
    # Supprimer un téléphone déjà supprimé ne plante pas
    assert client.delete(f"/devices/{TOKEN}", headers=sarra).status_code == 204

    bad = {"token": TOKEN, "platform": "nokia"}
    assert client.post("/devices", json=bad, headers=sarra).status_code == 422


def test_device_follows_the_account_that_logged_in_last(client, db):
    sarra_id, sarra = _user(client, "Sarra", "sarra@mail.com")
    amine_id, amine = _user(client, "Amine", "amine@mail.com")
    body = {"token": TOKEN, "platform": "android"}

    client.post("/devices", json=body, headers=sarra)
    client.post("/devices", json=body, headers=amine)  # même téléphone, autre compte

    device = db.query(DeviceToken).filter_by(token=TOKEN).one()
    assert device.user_id == amine_id

    # Sarra ne peut plus supprimer ce téléphone : il n'est plus à elle
    client.delete(f"/devices/{TOKEN}", headers=sarra)
    assert db.query(DeviceToken).filter_by(token=TOKEN).count() == 1