from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.services import review_analysis_service
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.review import Review
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewListOut, ReviewOut


def _short_name(full_name: str) -> str:
    """« Amine Ben Salah » devient « Amine B. » : on protège la vie privée."""
    parts = full_name.strip().split()
    if len(parts) < 2:
        return full_name
    return f"{parts[0]} {parts[1][0].upper()}."


def _to_out(review: Review, patient_name: str) -> ReviewOut:
    return ReviewOut(
        id=review.id,
        doctor_id=review.doctor_id,
        appointment_id=review.appointment_id,
        patient_name=_short_name(patient_name),
        rating=review.rating,
        comment=review.comment,
        sentiment=review.sentiment,
        themes=review.themes,
        created_at=review.created_at,
    )


def create_review(db: Session, user: User, appointment_id: int, data: ReviewCreate) -> ReviewOut:
    appointment = db.get(Appointment, appointment_id)

    # Règle 1 : son propre rendez-vous (404 pour ne pas révéler celui d'un autre)
    if appointment is None or appointment.patient_id != user.id:
        raise HTTPException(status_code=404, detail="Rendez-vous introuvable")

    # Règle 2 : consultation terminée
    if appointment.status != "completed":
        raise HTTPException(status_code=409, detail="Le rendez-vous n'est pas terminé")
    
    # L'IA lit le commentaire (ou le plan B utilise la note)
    analysis = review_analysis_service.analyze(data.comment, data.rating)

    review = Review(
        patient_id=user.id,
        doctor_id=appointment.doctor_id,
        appointment_id=appointment.id,
        rating=data.rating,
        comment=data.comment,
        sentiment=analysis["sentiment"],
        sentiment_score=analysis["score"],
        themes=analysis["themes"],
        method=analysis["method"],
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        # Règle 3 : la base refuse un deuxième avis (appointment_id unique)
        db.rollback()
        raise HTTPException(status_code=409, detail="Vous avez déjà noté ce rendez-vous")
    db.refresh(review)
    return _to_out(review, user.name)


def list_doctor_reviews(db: Session, doctor_id: int, skip: int = 0, limit: int = 20) -> ReviewListOut:
    if db.get(Doctor, doctor_id) is None:
        raise HTTPException(status_code=404, detail="Médecin introuvable")

    query = (
        select(Review, User.name)
        .join(User, Review.patient_id == User.id)
        .where(Review.doctor_id == doctor_id, Review.hidden.is_(False))
    )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(Review.created_at.desc()).offset(skip).limit(limit)).all()
    return ReviewListOut(items=[_to_out(r, n) for r, n in rows], total=total)


def list_my_reviews(db: Session, user: User) -> ReviewListOut:
    rows = db.scalars(
        select(Review).where(Review.patient_id == user.id).order_by(Review.created_at.desc())
    ).all()
    return ReviewListOut(items=[_to_out(r, user.name) for r in rows], total=len(rows))