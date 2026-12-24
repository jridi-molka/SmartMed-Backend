from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole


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