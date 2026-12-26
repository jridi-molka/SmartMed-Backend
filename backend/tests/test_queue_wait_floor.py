from datetime import date, datetime, time

from app.services.queue_service import wait_with_appointment

DAY = date(2026, 12, 26)
START = time(15, 0)


def test_en_avance_on_attend_au_moins_le_rendez_vous():
    now = datetime(2026, 12, 26, 13, 54)
    assert wait_with_appointment(40, DAY, START, now) == 66


def test_proche_de_l_heure_la_file_compte():
    now = datetime(2026, 12, 26, 14, 50)
    assert wait_with_appointment(40, DAY, START, now) == 40


def test_heure_passee_la_file_compte():
    now = datetime(2026, 12, 26, 15, 10)
    assert wait_with_appointment(20, DAY, START, now) == 20