"""Crée des patients de démonstration (patient2 à patient6).

Utilisation (depuis le dossier backend) :
    SEED_PATIENT_PASSWORD=123456 python -m app.db.seed_patients

Le mot de passe vient de la variable d'environnement : il n'est jamais écrit
dans le code. Le script peut être relancé sans danger : un patient déjà
présent n'est pas recréé.
"""
import os
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole

NAMES = [
    "Amine Ben Salah",
    "Sarra Trabelsi",
    "Yassine Mrad",
    "Ines Gharbi",
    "Karim Jlassi",
]


def seed(db, password):
    created = 0
    for i, name in enumerate(NAMES, start=2):
        email = f"patient{i}@gmail.com"
        if db.scalar(select(User).where(User.email == email)):
            continue
        db.add(
            User(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=UserRole.PATIENT,
            )
        )
        created += 1
    db.commit()
    return created


def main():
    password = os.environ.get("SEED_PATIENT_PASSWORD")
    if not password:
        sys.exit("Définissez SEED_PATIENT_PASSWORD (ex. SEED_PATIENT_PASSWORD=123456)")
    with SessionLocal() as db:
        created = seed(db, password)
    print(f"{created} patient(s) créé(s)")


if __name__ == "__main__":
    main()