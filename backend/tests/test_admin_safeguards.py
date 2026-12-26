import re
from datetime import datetime, time, timedelta

import pytest

from app.models.user import User, UserRole
from tests.helpers import create_doctor, doctor_header, patient_header
from tests.helpers_queue import insert_appointment
from tests.test_admin_users import _admin_headers


@pytest.mark.parametrize("role", ["patient", "doctor"])
def test_every_admin_operation_forbidden(client, db, role):
    create_doctor(db)
    headers = doctor_header(client) if role == "doctor" else patient_header(client)
    checked = set()
    for path, operations in client.app.openapi()["paths"].items():
        if not path.startswith("/admin/"):
            continue
        for method in operations.keys() & {"get", "post", "patch", "put", "delete"}:
            url = re.sub(r"\{[^}]+\}", "1", path)
            kwargs = {"json": {}} if method in {"post", "patch", "put"} else {}
            if path == "/admin/stats":
                kwargs["params"] = {"from": "2026-12-01", "to": "2026-12-31"}
            response = client.request(method, url, headers=headers, **kwargs)
            assert response.status_code == 403, (role, method, path, response.text)
            checked.add((method, path))
    assert ("patch", "/admin/users/{user_id}") in checked


def test_doctor_warning_keeps_future_bookings(client, db, monkeypatch):
    now = datetime(2026, 12, 26, 12)
    monkeypatch.setattr("app.services.admin_service.now_local", lambda: now)
    headers = _admin_headers(client, db)
    doctor = create_doctor(db)
    patient_header(client)
    patient = db.query(User).filter_by(role=UserRole.PATIENT).one()
    bookings = [
        insert_appointment(db, patient.id, doctor.id, time(hour),
                           now.date() + timedelta(days=days), status)
        for days, hour, status in [(0, 10, "booked"), (0, 14, "booked"),
                                   (1, 9, "booked"), (1, 10, "cancelled")]
    ]
    users = client.get("/admin/users", headers=headers).json()["items"]
    counts = {user["role"]: user["upcoming_appointments"] for user in users}
    assert counts == {"admin": 0, "patient": 0, "doctor": 2}
    for active in (False, True):
        r = client.patch(f"/admin/users/{doctor.user_id}", headers=headers,
                         json={"is_active": active})
        assert r.status_code == 200
        assert r.json()["is_active"] is active
        assert r.json()["upcoming_appointments"] == 2
        db.expire_all()
        assert [a.status for a in bookings] == ["booked"] * 3 + ["cancelled"]
