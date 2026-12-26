from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.notification import DeviceToken, Notification
from app.models.user import User


# ---------- Téléphones (pour les notifications push, plus tard) ----------

def register_device(db: Session, user: User, token: str, platform: str) -> None:
    device = db.scalar(select(DeviceToken).where(DeviceToken.token == token))
    if device is None:
        db.add(DeviceToken(user_id=user.id, token=token, platform=platform))
    else:
        # Le même téléphone peut changer de compte : on le rattache au bon.
        device.user_id = user.id
        device.platform = platform
        device.last_seen_at = func.now()
    db.commit()


def unregister_device(db: Session, user: User, token: str) -> None:
    device = db.scalar(
        select(DeviceToken).where(
            DeviceToken.token == token, DeviceToken.user_id == user.id
        )
    )
    if device is not None:  # pas d'erreur si le téléphone n'existe plus
        db.delete(device)
        db.commit()


# ---------- Notifications ----------

def create_notification(
    db: Session,
    user_id: int,
    type: str,
    title: str,
    body: str,
    data: dict | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id, type=type, title=title, body=body, data=data
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def list_for_user(
    db: Session, user: User, unread_only: bool, skip: int, limit: int
) -> tuple[list[Notification], int]:
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(
        stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return list(items), total


def unread_count(db: Session, user: User) -> int:
    return db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )


def mark_read(db: Session, user: User, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    # 404 aussi si elle appartient à quelqu'un d'autre : on ne révèle rien.
    if notification is None or notification.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found")
    if notification.read_at is None:
        notification.read_at = func.now()
        db.commit()
        db.refresh(notification)
    return notification


def mark_all_read(db: Session, user: User) -> int:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=func.now())
    )
    db.commit()
    return result.rowcount