from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.services import admin_service, admin_stats_service
from app.schemas.admin import (
    AdminStatsOut,
    AdminDoctorCreate,
    AdminDoctorListOut,
    AdminDoctorOut,
    AdminDoctorUpdate,
    AdminUserListOut,
    AdminUserOut,
    AdminUserUpdate,
    AdminReviewListOut,
    AdminReviewOut,
    AdminReviewUpdate,

)


router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=AdminUserListOut)
def list_users(
    role: UserRole | None = None,
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("admin")),
):
    items, total = admin_service.list_users(db, role, q, is_active, skip, limit)
    return {"items": items, "total": total}


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int,
    data: AdminUserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    return admin_service.set_active(db, admin, user_id, data.is_active)



@router.post(
    "/doctors", response_model=AdminDoctorOut, status_code=status.HTTP_201_CREATED
)
def create_doctor(
    data: AdminDoctorCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("admin")),
):
    return admin_service.create_doctor(db, data)


@router.get("/doctors", response_model=AdminDoctorListOut)
def list_doctors(
    verified: bool | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("admin")),
):
    items, total = admin_service.list_doctors(db, verified, skip, limit)
    return {"items": items, "total": total}


@router.patch("/doctors/{doctor_id}", response_model=AdminDoctorOut)
def update_doctor(
    doctor_id: int,
    data: AdminDoctorUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("admin")),
):
    return admin_service.set_verified(db, doctor_id, data.is_verified)


@router.get("/reviews", response_model=AdminReviewListOut)
def list_reviews(
    hidden: bool | None = None,
    sentiment: str | None = Query(default=None, max_length=20),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("admin")),
):
    items, total = admin_service.list_reviews(db, hidden, sentiment, skip, limit)
    return {"items": items, "total": total}


@router.patch("/reviews/{review_id}", response_model=AdminReviewOut)
def update_review(
    review_id: int,
    data: AdminReviewUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("admin")),
):
    return admin_service.set_review_hidden(db, review_id, data.hidden, data.reason)
@router.get("/stats", response_model=AdminStatsOut)
def get_admin_stats(
    date_from: date = Query(..., alias="from"),
    date_to: date = Query(..., alias="to"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role("admin")),
):
    if date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La date de début ne peut pas dépasser la date de fin.",
        )

    return admin_stats_service.get_admin_stats(db, date_from, date_to)
