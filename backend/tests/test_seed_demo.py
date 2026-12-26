from datetime import date

from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.review import Review
from app.models.user import User, UserRole
from scripts.seed_demo import seed


def test_seed_demo_replay(db, monkeypatch):
    monkeypatch.setattr("scripts.seed_demo.settings.ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setattr("scripts.seed_demo.settings.ADMIN_PASSWORD", "demo-test-only")
    for role in ("DOCTOR", "PATIENT"):
        monkeypatch.setenv(f"SEED_{role}_PASSWORD", "demo-test-only")
    day = date(2026, 12, 26)
    result = seed(db, day)
    db.commit()
    assert result["positions"] == 15
    assert db.query(Doctor).filter(Doctor.latitude.isnot(None), Doctor.longitude.isnot(None)).count() == 15
    assert db.query(User).filter_by(role=UserRole.PATIENT).count() == 5
    assert db.query(User).filter_by(role=UserRole.ADMIN).count() == 1
    assert db.query(Appointment).filter_by(date=day, status="booked").count() == 3
    assert db.query(Review).count() == 10
    assert seed(db, day) == {}
