from datetime import datetime

from app.services.queue_service import remaining_wait


def at(hour, minute):
    return datetime(2026, 12, 26, hour, minute)


def test_l_attente_baisse_avec_le_temps():
    assert remaining_wait(20, at(14, 40), at(14, 30), at(14, 48)) == 12


def test_l_attente_ne_descend_pas_sous_5_min():
    assert remaining_wait(20, at(14, 40), at(14, 30), at(15, 20)) == 5