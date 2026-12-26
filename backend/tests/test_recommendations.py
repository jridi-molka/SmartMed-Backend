from datetime import time

from app.models.doctor import DoctorSchedule
from app.services import recommendation_service
from tests.helpers import add_doctor, create_doctor, doctor_header, patient_header

PATIENT = {"lat": 36.8065, "lon": 10.1815}   # centre de Tunis


def add_week_schedule(db, doctor):
    """Horaires de 8 h à 20 h tous les jours : le médecin a un créneau libre demain."""
    for weekday in range(7):
        db.add(DoctorSchedule(doctor_id=doctor.id, weekday=weekday,
                              start_time=time(8, 0), end_time=time(20, 0)))
    db.commit()


def get_reco(client, headers, **params):
    return client.get("/recommendations", params={**PATIENT, **params}, headers=headers)


# ---------- Le cas normal ----------

def test_liste_classee_avec_score_et_raisons(client, db):
    add_doctor(db, "a@mail.com", "Dr A", 36.8100, 10.1800)
    add_doctor(db, "b@mail.com", "Dr B", 36.8625, 10.1956)
    headers = patient_header(client)

    r = get_reco(client, headers)

    assert r.status_code == 200
    body = r.json()
    assert body["method"] == "score"
    assert len(body["items"]) == 2
    scores = [item["score"] for item in body["items"]]
    assert scores == sorted(scores, reverse=True)        # du meilleur au moins bon
    for item in body["items"]:
        assert item["reasons"]                            # chaque médecin a ses raisons
        assert "name" in item["doctor"]                   # la fiche complète est renvoyée


def test_medecin_disponible_passe_devant(client, db):
    # Même endroit, même note (aucun avis) : seule la disponibilité les sépare
    complet = add_doctor(db, "complet@mail.com", "Dr Complet", 36.8100, 10.1800)
    libre = add_doctor(db, "libre@mail.com", "Dr Libre", 36.8100, 10.1800)
    add_week_schedule(db, libre)
    headers = patient_header(client)

    body = get_reco(client, headers).json()

    assert [item["doctor"]["id"] for item in body["items"]] == [libre.id, complet.id]
    assert any("créneau libre" in reason for reason in body["items"][0]["reasons"])


def test_filtre_specialite(client, db):
    add_doctor(db, "cardio@mail.com", "Dr Cardio", 36.8100, 10.1800, specialty="Cardiologue")
    derma = add_doctor(db, "derma@mail.com", "Dr Derma", 36.8110, 10.1810, specialty="Dermatologue")
    headers = patient_header(client)

    body = get_reco(client, headers, specialty="Dermatologue").json()

    assert [item["doctor"]["id"] for item in body["items"]] == [derma.id]


def test_personne_dans_le_rayon(client, db):
    add_doctor(db, "loin@mail.com", "Dr Sfax", 34.7406, 10.7603, city="Sfax")
    headers = patient_header(client)

    r = get_reco(client, headers, radius_km=10)

    assert r.status_code == 200
    assert r.json() == {"items": [], "method": "score"}


def test_medecin_non_valide_jamais_recommande(client, db):
    visible = add_doctor(db, "ok@mail.com", "Dr Validé", 36.8100, 10.1800)
    add_doctor(db, "wait@mail.com", "Dr En attente", 36.8110, 10.1810, verified=False)
    headers = patient_header(client)

    body = get_reco(client, headers).json()

    assert [item["doctor"]["id"] for item in body["items"]] == [visible.id]


# ---------- Le plan B ----------

def test_plan_b_si_le_score_plante(client, db, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("score indisponible")
    monkeypatch.setattr(recommendation_service, "_rank_with_score", broken)
    add_doctor(db, "a@mail.com", "Dr A", 36.8100, 10.1800)
    headers = patient_header(client)

    r = get_reco(client, headers)

    assert r.status_code == 200                           # l'appli ne plante pas
    body = r.json()
    assert body["method"] == "fallback"
    assert body["items"][0]["score"] is None
    assert body["items"][0]["reasons"]


# ---------- La sécurité et la validation ----------

def test_medecin_ne_peut_pas_demander(client, db):
    create_doctor(db)
    r = get_reco(client, doctor_header(client))
    assert r.status_code == 403


def test_position_obligatoire(client, db):
    headers = patient_header(client)
    r = client.get("/recommendations", headers=headers)
    assert r.status_code == 422


def test_rayon_et_limite_bornes(client, db):
    headers = patient_header(client)
    assert get_reco(client, headers, radius_km=100).status_code == 422
    assert get_reco(client, headers, limit=500).status_code == 422


def test_sans_token_refuse(client, db):
    r = client.get("/recommendations", params=PATIENT)
    assert r.status_code == 401