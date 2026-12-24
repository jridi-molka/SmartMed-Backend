from sqlalchemy import func, select

from app.db.create_admin import create_admin
from app.models.user import User, UserRole


def _count(db, email):
    return db.scalar(select(func.count()).select_from(User).where(User.email == email))


def test_create_admin_creates_account(db):
    assert create_admin(db, "admin@mail.com", "motdepasse1") == "created"

    user = db.scalar(select(User).where(User.email == "admin@mail.com"))
    assert user.role == UserRole.ADMIN
    # le mot de passe est chiffré, jamais stocké en clair
    assert user.password_hash != "motdepasse1"


def test_create_admin_promotes_existing_user(client, db):
    # un patient normal s'inscrit
    client.post(
        "/auth/register",
        json={"name": "Sarra", "email": "sarra@mail.com", "password": "123456"},
    )

    assert create_admin(db, "sarra@mail.com", "nouveaumdp1") == "updated"

    # toujours un seul compte, devenu admin
    assert _count(db, "sarra@mail.com") == 1
    user = db.scalar(select(User).where(User.email == "sarra@mail.com"))
    assert user.role == UserRole.ADMIN

    # le nouveau mot de passe fonctionne, l'ancien non
    ok = client.post(
        "/auth/login", json={"email": "sarra@mail.com", "password": "nouveaumdp1"}
    )
    assert ok.status_code == 200
    ancien = client.post(
        "/auth/login", json={"email": "sarra@mail.com", "password": "123456"}
    )
    assert ancien.status_code != 200


def test_create_admin_can_be_run_twice(db):
    assert create_admin(db, "admin@mail.com", "motdepasse1") == "created"
    assert create_admin(db, "admin@mail.com", "motdepasse1") == "updated"
    assert _count(db, "admin@mail.com") == 1