from sqlalchemy import select

from app.models.user import User

USER = {"name": "Sarra", "email": "sarra@mail.com", "password": "123456"}


def _login(client, password=USER["password"]):
    return client.post(
        "/auth/login", json={"email": USER["email"], "password": password}
    )


def _set_active(db, value):
    user = db.scalar(select(User).where(User.email == USER["email"]))
    user.is_active = value
    db.commit()


def _token(client):
    client.post("/auth/register", json=USER)
    return _login(client).json()["access_token"]


def test_active_account_can_use_the_api(client):
    token = _token(client)
    r = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200


def test_disabled_account_token_is_refused(client, db):
    token = _token(client)  # token émis alors que le compte était actif
    _set_active(db, False)

    r = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403
    assert r.json()["detail"] == "Account disabled"


def test_disabled_account_cannot_login(client, db):
    client.post("/auth/register", json=USER)
    _set_active(db, False)

    r = _login(client)
    assert r.status_code == 403
    assert r.json()["detail"] == "Account disabled"


def test_disabled_account_wrong_password_stays_401(client, db):
    # on ne révèle pas qu'un compte est désactivé sans le bon mot de passe
    client.post("/auth/register", json=USER)
    _set_active(db, False)

    r = _login(client, password="mauvais-mot-de-passe")
    assert r.status_code == 401


def test_reactivated_account_works_again(client, db):
    token = _token(client)
    _set_active(db, False)
    _set_active(db, True)

    r = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200