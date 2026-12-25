from datetime import time

from app.core.security import hash_password
from app.models.doctor import Doctor, DoctorSchedule
from app.models.user import User, UserRole


def create_doctor(db, weekday=0, start=time(9, 0), end=time(12, 0), duration=20,is_verified=True):
    user = User(
        name="Dr Salma", email="salma@mail.com",
        password_hash=hash_password("123456"), role=UserRole.DOCTOR,
    )
    db.add(user)
    db.flush()
    doctor = Doctor(user_id=user.id, specialty=" Cardiologue", city="Tunis",
                    consultation_duration_min=duration)
    db.add(doctor)
    db.flush()
    db.add(DoctorSchedule(doctor_id=doctor.id, weekday=weekday,
                          start_time=start, end_time=end))
    db.commit()
    return doctor
def patient_header(client, email="karim@mail.com"):
    client.post("/auth/register",
                json={"name": "Karim", "email": email, "password": "123456"})
    token = client.post("/auth/login",
                        json={"email": email, "password": "123456"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def doctor_header(client):
    token = client.post("/auth/login",
                        json={"email": "salma@mail.com", "password": "123456"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def add_doctor(db, email, name, lat, lon, specialty="Cardiologue", city="Tunis",
               verified=True, active=True):
    """Crée un médecin à une position donnée (lat/lon peuvent être None)."""
    user = User(name=name, email=email, is_active=active,
                password_hash=hash_password("123456"), role=UserRole.DOCTOR)
    db.add(user)
    db.flush()
    doctor = Doctor(user_id=user.id, specialty=specialty, city=city,
                    consultation_duration_min=20, latitude=lat, longitude=lon,
                    is_verified=verified)
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    return doctor