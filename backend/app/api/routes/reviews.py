from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role  # adapte aux chemins de ton projet
from app.db.session import get_db
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewListOut, ReviewOut
from app.services import review_service

router = APIRouter(tags=["reviews"])


@router.post("/appointments/{appointment_id}/review", response_model=ReviewOut, status_code=201)
def create_review(appointment_id: int, data: ReviewCreate, db: Session = Depends(get_db),
                  user: User = Depends(require_role("patient"))):
    return review_service.create_review(db, user, appointment_id, data)


@router.get("/doctors/{doctor_id}/reviews", response_model=ReviewListOut)
def doctor_reviews(doctor_id: int, skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return review_service.list_doctor_reviews(db, doctor_id, skip, limit)


@router.get("/reviews/me", response_model=ReviewListOut)
def my_reviews(db: Session = Depends(get_db), user: User = Depends(require_role("patient"))):
    return review_service.list_my_reviews(db, user)