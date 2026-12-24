"""Crée (ou met à jour) le compte administrateur.

Utilisation (depuis le dossier backend) :
    python -m app.db.create_admin

L'email et le mot de passe viennent du fichier .env (ADMIN_EMAIL et
ADMIN_PASSWORD) : ils ne sont jamais écrits dans le code.

Le script peut être relancé sans danger : si le compte existe déjà,
son mot de passe est remis à jour et son rôle reste « admin ».
"""
import sys

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole

MIN_PASSWORD_LENGTH = 8


def create_admin(db, email, password, name="Administrateur"):
    """Crée ou met à jour l'admin. Renvoie « created » ou « updated »."""
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        db.add(
            User(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
            )
        )
        action = "created"
    else:
        user.password_hash = hash_password(password)
        user.role = UserRole.ADMIN
        action = "updated"
    db.commit()
    return action


def main():
    email = (settings.ADMIN_EMAIL or "").strip().lower()
    password = settings.ADMIN_PASSWORD or ""
    if not email or not password:
        sys.exit("ADMIN_EMAIL et ADMIN_PASSWORD doivent être définis dans .env")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Mot de passe trop court (minimum {MIN_PASSWORD_LENGTH} caractères)")

    with SessionLocal() as db:
        action = create_admin(db, email, password)
    print(f"Compte admin {email} : {action}")


if __name__ == "__main__":
    main()