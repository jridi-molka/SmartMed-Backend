from app.core.security import hash_password
from app.models.doctor import Doctor
from app.models.user import User, UserRole
from tests.helpers import patient_header

# Le patient est au centre de Tunis
PATIENT = {"lat": 36.8065, "lon": 10.1815}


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


def setup_three_doctors(db):
    """Un médecin tout près, un à environ 6 km (Ariana), un très loin (Sfax)."""
    near = add_doctor(db, "near@mail.com", "Dr Proche", 36.8100, 10.1800)
    ariana = add_doctor(db, "ariana@mail.com", "Dr Ariana", 36.8625, 10.1956)
    sfax = add_doctor(db, "sfax@mail.com", "Dr Sfax", 34.7406, 10.7603, city="Sfax")
    return near, ariana, sfax


# ---------- Le cas normal ----------

def test_rayon_et_tri_par_distance(client, db):
    near, ariana, _ = setup_three_doctors(db)
    headers = patient_header(client)

    r = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 10}, headers=headers)

    assert r.status_code == 200
    body = r.json()
    ids = [d["id"] for d in body["items"]]
    assert ids == [near.id, ariana.id]        # Sfax exclu, et du plus proche au plus loin
    assert body["total"] == 2
    assert body["items"][0]["distance_km"] < 1
    assert 5 < body["items"][1]["distance_km"] < 8


def test_grand_rayon_inclut_plus_de_medecins(client, db):
    setup_three_doctors(db)
    headers = patient_header(client)

    small = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 2}, headers=headers).json()
    big = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 10}, headers=headers).json()

    assert small["total"] == 1
    assert big["total"] == 2


def test_aucun_medecin_dans_le_rayon(client, db):
    setup_three_doctors(db)
    headers = patient_header(client)

    r = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 0.1}, headers=headers)

    assert r.status_code == 200               # pas une erreur : juste une liste vide
    assert r.json() == {"items": [], "total": 0}


def test_medecin_sans_position_exclu(client, db):
    add_doctor(db, "nopos@mail.com", "Dr Sans Position", None, None)
    headers = patient_header(client)

    r = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 50}, headers=headers)

    assert r.json()["total"] == 0


def test_filtre_specialite(client, db):
    add_doctor(db, "cardio@mail.com", "Dr Cardio", 36.8100, 10.1800, specialty="Cardiologue")
    derma = add_doctor(db, "derma@mail.com", "Dr Derma", 36.8110, 10.1810, specialty="Dermatologue")
    headers = patient_header(client)

    r = client.get("/doctors/nearby",
                   params={**PATIENT, "radius_km": 10, "specialty": "dermatologue"},
                   headers=headers)

    ids = [d["id"] for d in r.json()["items"]]
    assert ids == [derma.id]                  # et la casse n'a pas d'importance


# ---------- La validation ----------

def test_rayon_trop_grand_refuse(client, db):
    headers = patient_header(client)
    r = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 100}, headers=headers)
    assert r.status_code == 422


def test_coordonnees_invalides_refusees(client, db):
    headers = patient_header(client)
    for bad in ({"lat": 200, "lon": 10}, {"lat": 36, "lon": -500}):
        r = client.get("/doctors/nearby", params=bad, headers=headers)
        assert r.status_code == 422


def test_position_obligatoire(client, db):
    headers = patient_header(client)
    r = client.get("/doctors/nearby", headers=headers)   # ni lat ni lon
    assert r.status_code == 422


def test_sans_token_refuse(client, db):
    r = client.get("/doctors/nearby", params=PATIENT)
    assert r.status_code == 401

def test_medecin_non_valide_cache(client, db):
    visible = add_doctor(db, "ok@mail.com", "Dr Validé", 36.8100, 10.1800)
    add_doctor(db, "wait@mail.com", "Dr En attente", 36.8110, 10.1810, verified=False)
    headers = patient_header(client)

    near = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 10}, headers=headers).json()
    search = client.get("/doctors", headers=headers).json()

    assert [d["id"] for d in near["items"]] == [visible.id]
    assert [d["id"] for d in search["items"]] == [visible.id]


def test_compte_desactive_cache(client, db):
    visible = add_doctor(db, "ok@mail.com", "Dr Actif", 36.8100, 10.1800)
    add_doctor(db, "off@mail.com", "Dr Désactivé", 36.8110, 10.1810, active=False)
    headers = patient_header(client)

    near = client.get("/doctors/nearby", params={**PATIENT, "radius_km": 10}, headers=headers).json()

    assert [d["id"] for d in near["items"]] == [visible.id]