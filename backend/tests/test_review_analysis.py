import pytest

from app.services import review_analysis_service as ras


def fake_model(result):
    """Une fausse IA qui répond toujours `result`."""
    return lambda text: result


def broken_model(text):
    """Une fausse IA en panne."""
    raise RuntimeError("modèle introuvable")


# ---------- Le modèle est utilisé ----------

def test_modele_sur_de_lui_est_utilise(monkeypatch):
    monkeypatch.setattr(ras, "call_model",
                        fake_model({"sentiment": "negative", "score": 0.9, "themes": ["attente"]}))

    r = ras.analyze("Deux heures d'attente", rating=5)

    assert r["method"] == "model"
    assert r["sentiment"] == "negative"   # c'est le texte qui décide, pas la note
    assert r["themes"] == ["attente"]
    assert r["score"] == 0.9


# ---------- Le plan B ----------

def test_confiance_faible_la_note_decide(monkeypatch):
    monkeypatch.setattr(ras, "call_model",
                        fake_model({"sentiment": "positive", "score": 0.3, "themes": ["compétence"]}))

    r = ras.analyze("Compétent mais longue attente", rating=3)

    assert r["method"] == "rules"
    assert r["sentiment"] == "neutral"        # 3 étoiles = neutre
    assert r["themes"] == ["compétence"]      # on garde les thèmes de l'IA


def test_modele_en_panne_la_note_decide(monkeypatch):
    monkeypatch.setattr(ras, "call_model", broken_model)

    r = ras.analyze("Attente beaucoup trop longue", rating=1)

    assert r["method"] == "rules"
    assert r["sentiment"] == "negative"
    assert "attente" in r["themes"]           # thèmes trouvés par mots-clés


def test_reponse_bizarre_du_modele(monkeypatch):
    monkeypatch.setattr(ras, "call_model",
                        fake_model({"sentiment": "génial", "score": 0.99, "themes": []}))

    r = ras.analyze("Très bien", rating=4)

    assert r["method"] == "rules"
    assert r["sentiment"] == "positive"


def test_commentaire_vide_n_appelle_pas_le_modele(monkeypatch):
    def must_not_be_called(text):
        raise AssertionError("le modèle ne doit pas être appelé sans texte")
    monkeypatch.setattr(ras, "call_model", must_not_be_called)

    for empty in (None, "", "   "):
        r = ras.analyze(empty, rating=5)
        assert r == {"sentiment": "positive", "score": None, "themes": [], "method": "rules"}


@pytest.mark.parametrize("rating, expected", [
    (1, "negative"), (2, "negative"), (3, "neutral"), (4, "positive"), (5, "positive"),
])
def test_sentiment_depuis_la_note(rating, expected):
    assert ras.sentiment_from_rating(rating) == expected


# ---------- Le branchement dans l'API ----------

def test_avis_publie_est_analyse(client, db, monkeypatch):
    from datetime import date, time
    from tests.helpers import create_doctor, patient_header
    from tests.helpers_queue import get_user_id, insert_appointment

    monkeypatch.setattr(ras, "call_model",
                        fake_model({"sentiment": "positive", "score": 0.95, "themes": ["écoute"]}))
    doctor = create_doctor(db)
    headers = patient_header(client)
    appt = insert_appointment(db, get_user_id(client, headers), doctor.id, time(9, 0),
                              day=date(2026, 12, 1), status="completed")

    r = client.post(f"/appointments/{appt.id}/review",
                    json={"rating": 5, "comment": "Très à l'écoute"}, headers=headers)

    assert r.status_code == 201
    assert r.json()["sentiment"] == "positive"
    assert r.json()["themes"] == ["écoute"]