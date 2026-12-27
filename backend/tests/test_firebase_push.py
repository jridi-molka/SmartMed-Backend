from datetime import time
from unittest.mock import Mock

import pytest
from firebase_admin import messaging
from app.core.config import settings
from app.models.notification import DeviceToken, Notification
from app.services import notification_service as service
from tests.helpers import create_doctor, doctor_header
from tests.test_queue_doctor import call_next
from tests.test_queue_notifications import _patient_in_queue


@pytest.fixture
def patient(client, db, monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS", None)
    doctor = create_doctor(db)
    uid, headers = _patient_in_queue(client, db, doctor, "Test", "push@mail.com", time(9))
    for token in ("test-token-first", "test-token-second"):
        assert client.post("/devices", headers=headers, json={
            "token": token, "platform": "web"
        }).status_code == 201
    return uid


def test_fcm_failure_preserves_call_and_history(client, db, patient, monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS", "mock")
    send = Mock(side_effect=RuntimeError("offline"))
    monkeypatch.setattr(service, "_send", send)
    assert call_next(client, doctor_header(client)).status_code == 200
    assert send.call_count == 2
    item = db.query(Notification).filter_by(user_id=patient, type="queue_called").one()
    assert not item.sent_push
    assert db.query(DeviceToken).count() == 2


def test_fcm_unregistered_and_success(db, patient, monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS", "mock")
    monkeypatch.setattr("firebase_admin.get_app", lambda name: object())
    send = Mock(side_effect=[messaging.UnregisteredError("expired"), "ok"])
    monkeypatch.setattr(messaging, "send", send)
    item = service.create_notification(db, patient, "test", "private", "private")
    assert item.sent_push and send.call_count == 2
    assert db.query(DeviceToken).one().token == send.call_args.args[0].token
    assert "private" not in send.call_args.args[0].notification.body


def test_disabled(db, patient, monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS", None)
    send = Mock()
    monkeypatch.setattr(service, "_send", send)
    assert not service.create_notification(db, patient, "test", "title", "body").sent_push
    send.assert_not_called()
