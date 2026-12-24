from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.core.security import hash_password
from app.models.doctor import Doctor
from app.schemas.admin import AdminDoctorCreate, AdminDoctorOut

def list_users(
    db: Session,
    role: UserRole | None,
    q: str | None,
    is_active: bool | None,
    skip: int,
    limit: int,
) -> tuple[list[User], int]:
    stmt = select(User)
    if role is not None:
        stmt = stmt.where(User.role == role)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.name.ilike(like), User.email.ilike(like)))
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    users = db.scalars(stmt.order_by(User.id).offset(skip).limit(limit)).all()
    return list(users), total


def set_active(db: Session, admin: User, user_id: int, is_active: bool) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.id == admin.id and not is_active:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Admin cannot disable own account"
        )
    user.is_active = is_active
    db.commit()
    db.refresh(user)
    return user


def _doctor_out(doctor: Doctor, user: User) -> AdminDoctorOut:
    return AdminDoctorOut(
        id=doctor.id,
        user_id=user.id,
        name=user.name,
        email=user.email,
        specialty=doctor.specialty,
        city=doctor.city,
        is_verified=doctor.is_verified,
        is_active=user.is_active,
    )


def create_doctor(db: Session, data: AdminDoctorCreate) -> AdminDoctorOut:
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    user = User(
        name=data.name,
        email=email,
        password_hash=hash_password(data.password),
        role=UserRole.DOCTOR,
    )
    db.add(user)
    db.flush()  # donne un id au compte, sans valider encore

    # Créé par l'admin : le médecin est directement validé
    doctor = Doctor(
        user_id=user.id,
        is_verified=True,
        **data.model_dump(exclude={"name", "email", "password"}),
    )
    db.add(doctor)
    db.commit()  # compte + profil enregistrés ensemble, ou rien du tout
    db.refresh(user)
    db.refresh(doctor)
    return _doctor_out(doctor, user)


def list_doctors(
    db: Session, verified: bool | None, skip: int, limit: int
) -> tuple[list[AdminDoctorOut], int]:
    stmt = select(Doctor, User).join(User, Doctor.user_id == User.id)
    count_stmt = select(func.count(Doctor.id))
    if verified is not None:
        stmt = stmt.where(Doctor.is_verified == verified)
        count_stmt = count_stmt.where(Doctor.is_verified == verified)

    total = db.scalar(count_stmt)
    rows = db.execute(stmt.order_by(Doctor.id).offset(skip).limit(limit)).all()
    return [_doctor_out(d, u) for d, u in rows], total


def set_verified(db: Session, doctor_id: int, is_verified: bool) -> AdminDoctorOut:
    row = db.execute(
        select(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .where(Doctor.id == doctor_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found")
    doctor, user = row
    doctor.is_verified = is_verified
    db.commit()
    db.refresh(doctor)
    return _doctor_out(doctor, user)