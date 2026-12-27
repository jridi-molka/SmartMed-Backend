from fastapi import HTTPException, status
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.core.clock import now_local
from app.models.appointment import Appointment
from app.models.user import User, UserRole
from app.core.security import hash_password
from app.models.doctor import Doctor
from app.schemas.admin import AdminDoctorCreate, AdminDoctorOut, AdminReviewOut
from app.models.review import Review
from app.models.notification import Notification



from app.schemas.admin import AdminUserOut


def _with_upcoming(db: Session, users: list[User]) -> list[AdminUserOut]:
    ids = [u.id for u in users if u.role == UserRole.DOCTOR]
    counts = {}
    if ids:
        now = now_local()
        counts = dict(db.execute(
            select(Doctor.user_id, func.count(Appointment.id))
            .join(Appointment, Appointment.doctor_id == Doctor.id)
            .where(
                Doctor.user_id.in_(ids),
                Appointment.status == "booked",
                or_(
                    Appointment.date > now.date(),
                    (Appointment.date == now.date()) & (Appointment.start_time > now.time()),
                ),
            )
            .group_by(Doctor.user_id)
        ).all())
    return [
        AdminUserOut.model_validate(user).model_copy(
            update={"upcoming_appointments": counts.get(user.id, 0)}
        )
        for user in users
    ]


def list_users(
    db: Session,
    role: UserRole | None,
    q: str | None,
    is_active: bool | None,
    skip: int,
    limit: int,
) -> tuple[list[AdminUserOut], int]:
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
    return _with_upcoming(db, list(users)), total


def set_active(db: Session, admin: User, user_id: int, is_active: bool) -> AdminUserOut:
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
    return _with_upcoming(db, [user])[0]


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


def _review_out(review: Review, patient_name: str) -> AdminReviewOut:
    contradiction = (review.sentiment == "negative" and review.rating >= 4) or (
        review.sentiment == "positive" and review.rating <= 2
    )
    return AdminReviewOut(
        id=review.id,
        doctor_id=review.doctor_id,
        patient_id=review.patient_id,
        patient_name=patient_name,
        rating=review.rating,
        comment=review.comment,
        sentiment=review.sentiment,
        sentiment_score=review.sentiment_score,
        themes=review.themes,
        method=review.method,
        hidden=review.hidden,
        hidden_reason=review.hidden_reason,
        contradiction=contradiction,
        created_at=review.created_at,
    )


def list_reviews(
    db: Session,
    hidden: bool | None,
    sentiment: str | None,
    skip: int,
    limit: int,
) -> tuple[list[AdminReviewOut], int]:
    # Priorité : 0 = l'IA contredit la note, 1 = avis négatif, 2 = le reste
    contradiction = or_(
        and_(Review.sentiment == "negative", Review.rating >= 4),
        and_(Review.sentiment == "positive", Review.rating <= 2),
    )
    priority = case((contradiction, 0), (Review.sentiment == "negative", 1), else_=2)

    stmt = select(Review, User.name).join(User, User.id == Review.patient_id)
    if hidden is not None:
        stmt = stmt.where(Review.hidden == hidden)
    if sentiment:
        stmt = stmt.where(Review.sentiment == sentiment)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(
        stmt.order_by(priority, Review.created_at.desc(), Review.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return [_review_out(review, name) for review, name in rows], total


def set_review_hidden(
    db: Session, review_id: int, hidden: bool, reason: str | None
) -> AdminReviewOut:
    review = db.get(Review, review_id)
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")

    was_hidden = review.hidden
    review.hidden = hidden
    review.hidden_reason = reason if hidden else None

    # On prévient le patient seulement au moment où l'avis passe à "masqué"
    if hidden and not was_hidden:
        db.add(
            Notification(
                user_id=review.patient_id,
                type="review_hidden",
                title="Votre avis a été masqué",
                body=f"Motif : {reason}",
                data={"review_id": review.id},
            )
        )

    db.commit()
    db.refresh(review)
    patient = db.get(User, review.patient_id)
    return _review_out(review, patient.name)