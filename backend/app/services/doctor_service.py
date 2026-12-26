from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.doctor import Doctor, DoctorSchedule 
from app.models.user import User
from app.schemas.doctor import DoctorCreate, DoctorListOut, DoctorOut, DoctorUpdate, LocationIn
from app.schemas.schedule import ScheduleIn, ScheduleOut

from math import cos, radians
from app.services.geo import haversine_km
from app.models.review import Review

def _ratings_subquery():
    """Petit tableau : pour chaque médecin, sa moyenne et son nombre d'avis visibles."""
    return (
        select(
            Review.doctor_id.label("doctor_id"),
            func.avg(Review.rating).label("avg_rating"),
            func.count(Review.id).label("reviews_count"),
        )
        .where(Review.hidden.is_(False))
        .group_by(Review.doctor_id)
        .subquery()
    )


def _rating_of(db: Session, doctor_id: int) -> tuple[float | None, int]:
    """Moyenne et nombre d'avis d'UN médecin (pour les routes qui n'en renvoient qu'un)."""
    avg, count = db.execute(
        select(func.avg(Review.rating), func.count(Review.id))
        .where(Review.doctor_id == doctor_id, Review.hidden.is_(False))
    ).one()
    return avg, count

def _visible_only(query):
    """Garde seulement les médecins validés dont le compte est actif."""
    return query.where(Doctor.is_verified.is_(True), User.is_active.is_(True))

def _to_out(doctor: Doctor, name: str, avg_rating=None, reviews_count=0) -> DoctorOut:
    """Transforme une fiche médecin + son nom en réponse API."""
    return DoctorOut(
        id=doctor.id,
        user_id=doctor.user_id,
        name=name,
        specialty=doctor.specialty,
        bio=doctor.bio,
        address=doctor.address,
        city=doctor.city,
        consultation_duration_min=doctor.consultation_duration_min,
        latitude=doctor.latitude,
        longitude=doctor.longitude,
        avg_rating=round(float(avg_rating), 1) if avg_rating is not None else None,
        reviews_count=reviews_count or 0,
    )


def search_doctors(
    db: Session,
    specialty: str | None = None,
    city: str | None = None,
    name: str | None = None,
    sort: str = "name",
    skip: int = 0,
    limit: int = 20,
    min_rating: float | None = None,
) -> DoctorListOut:
    ratings = _ratings_subquery()
    query = (
        select(Doctor, User.name, ratings.c.avg_rating, ratings.c.reviews_count)
        .join(User, Doctor.user_id == User.id)
        .outerjoin(ratings, ratings.c.doctor_id == Doctor.id)
    )
    query = _visible_only(query)

    # Chaque filtre n'est ajouté que s'il est fourni.
    if specialty:
        query = query.where(func.lower(Doctor.specialty) == specialty.lower())
    if city:
        query = query.where(func.lower(Doctor.city) == city.lower())
    if name:
        query = query.where(User.name.ilike(f"%{name}%"))
    if min_rating is not None:
        # Arrondi comme à l'écran : un médecin affiché « 4,0 » passe le filtre 4
        query = query.where(func.round(ratings.c.avg_rating, 1) >= min_rating)

    # Nombre total de résultats, avant la pagination.
    total = db.scalar(select(func.count()).select_from(query.subquery()))

    if sort == "rating":
        order = [
            ratings.c.avg_rating.desc().nulls_last(),
            ratings.c.reviews_count.desc().nulls_last(),
            User.name.asc(),
        ]
    elif sort == "-name":
        order = [User.name.desc()]
    else:
        order = [User.name.asc()]

    rows = db.execute(
        query.order_by(*order, Doctor.id).offset(skip).limit(limit)
    ).all()
    return DoctorListOut(items=[_to_out(d, n, a, c) for d, n, a, c in rows], total=total)

def list_specialties(db: Session) -> list[str]:
    """Liste des spécialités présentes en base, sans doublon, triée."""
    stmt = select(Doctor.specialty).distinct().order_by(Doctor.specialty)
    return list(db.scalars(stmt).all())


def get_doctor(db: Session, doctor_id: int) -> DoctorOut:
    """Renvoie la fiche d'un médecin, ou une erreur 404 s'il n'existe pas."""
    row = db.execute(
        select(Doctor, User.name)
        .join(User, Doctor.user_id == User.id)
        .where(Doctor.id == doctor_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Médecin introuvable")
    doctor, name = row
    return _to_out(doctor, name)

def _get_my_doctor(db: Session, user: User) -> Doctor:
    """Cherche la fiche du médecin connecté (404 s'il n'en a pas encore)."""
    doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
    if doctor is None:
        raise HTTPException(status_code=404, detail="Profil médecin introuvable")
    return doctor


def create_my_profile(db: Session, user: User, data: DoctorCreate) -> DoctorOut:
    """Crée la fiche du médecin connecté (409 s'il en a déjà une)."""
    if db.scalar(select(Doctor).where(Doctor.user_id == user.id)):
        raise HTTPException(status_code=409, detail="Profil médecin déjà créé")
    doctor = Doctor(user_id=user.id, **data.model_dump())
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    return _to_out(doctor, user.name)


def get_my_profile(db: Session, user: User) -> DoctorOut:
    return _to_out(_get_my_doctor(db, user), user.name)


def update_my_profile(db: Session, user: User, data: DoctorUpdate) -> DoctorOut:
    """Modifie seulement les champs envoyés."""
    doctor = _get_my_doctor(db, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        # la spécialité et la durée sont obligatoires : on ignore un null
        if value is None and field in ("specialty", "consultation_duration_min"):
            continue
        setattr(doctor, field, value)
    db.commit()
    db.refresh(doctor)
    return _to_out(doctor, user.name)



def _schedule_of(db: Session, doctor_id: int) -> ScheduleOut:
    """Plages d'un médecin, triées par jour puis par heure de début."""
    rows = db.scalars(
        select(DoctorSchedule)
        .where(DoctorSchedule.doctor_id == doctor_id)
        .order_by(DoctorSchedule.weekday, DoctorSchedule.start_time)
    ).all()
    return ScheduleOut.model_validate({"days": rows}, from_attributes=True)


def get_my_schedule(db: Session, user: User) -> ScheduleOut:
    doctor = _get_my_doctor(db, user)
    return _schedule_of(db, doctor.id)


def replace_my_schedule(db: Session, user: User, data: ScheduleIn) -> ScheduleOut:
    """Remplace toute la semaine : on supprime les anciennes plages, puis on ajoute les nouvelles."""
    doctor = _get_my_doctor(db, user)
    db.execute(delete(DoctorSchedule).where(DoctorSchedule.doctor_id == doctor.id))
    for slot in data.days:
        db.add(
            DoctorSchedule(
                doctor_id=doctor.id,
                weekday=slot.weekday,
                start_time=slot.start_time,
                end_time=slot.end_time,
            )
        )
    db.commit()  # une seule transaction : tout est remplacé, ou rien
    return _schedule_of(db, doctor.id)


def get_doctor_schedule(db: Session, doctor_id: int) -> ScheduleOut:
    """Horaires publics d'un médecin (404 s'il n'existe pas)."""
    if db.get(Doctor, doctor_id) is None:
        raise HTTPException(status_code=404, detail="Médecin introuvable")
    return _schedule_of(db, doctor_id)

def update_my_location(db: Session, user: User, data: LocationIn) -> DoctorOut:
    doctor = _get_my_doctor(db, user)  # 404 si pas de profil
    doctor.latitude = data.latitude
    doctor.longitude = data.longitude
    db.commit()
    db.refresh(doctor)
    return _to_out(doctor, user.name)

KM_PER_DEGREE = 111.0  # 1 degré de latitude ≈ 111 km


def nearby_doctors(
    db: Session,
    lat: float,
    lon: float,
    radius_km: float = 10,
    specialty: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> DoctorListOut:
    """Médecins dans le rayon, triés du plus proche au plus loin."""
    # 1. Le carré autour du patient (en degrés)
    dlat = radius_km / KM_PER_DEGREE
    dlon = radius_km / (KM_PER_DEGREE * max(cos(radians(lat)), 0.01))

    ratings = _ratings_subquery()
    query = (
        select(Doctor, User.name, ratings.c.avg_rating, ratings.c.reviews_count)
        .join(User, Doctor.user_id == User.id)
        .outerjoin(ratings, ratings.c.doctor_id == Doctor.id)
        .where(Doctor.latitude.is_not(None), Doctor.longitude.is_not(None))
        .where(Doctor.latitude.is_not(None), Doctor.longitude.is_not(None))
        .where(Doctor.latitude.between(lat - dlat, lat + dlat))
        .where(Doctor.longitude.between(lon - dlon, lon + dlon))
    )
    query = _visible_only(query)
    if specialty:
        query = query.where(func.lower(Doctor.specialty) == specialty.lower())

    # 2. Distance exacte pour les médecins du carré seulement
    results = []
    for doctor, name, avg, count in db.execute(query).all():
        distance = haversine_km(lat, lon, doctor.latitude, doctor.longitude)
        if distance <= radius_km:  # le carré a des coins plus loin que le rayon
            out = _to_out(doctor, name, avg, count)
            out.distance_km = round(distance, 1)
            results.append(out)

    # 3. Tri et pagination
    results.sort(key=lambda d: d.distance_km)
    return DoctorListOut(items=results[skip : skip + limit], total=len(results))
def get_doctor(db: Session, doctor_id: int) -> DoctorOut:
    row = db.execute(
        select(Doctor, User.name)
        .join(User, Doctor.user_id == User.id)
        .where(Doctor.id == doctor_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Médecin introuvable")
    doctor, name = row
    return _to_out(doctor, name, *_rating_of(db, doctor.id))


def get_my_profile(db: Session, user: User) -> DoctorOut:
    doctor = _get_my_doctor(db, user)
    return _to_out(doctor, user.name, *_rating_of(db, doctor.id))