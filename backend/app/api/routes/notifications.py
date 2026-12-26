from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.notification import (
    DeviceRegister,
    NotificationListOut,
    NotificationOut,
    UnreadCountOut,
)
from app.services import notification_service

router = APIRouter(tags=["notifications"])


# N01 : enregistrer le téléphone de l'utilisateur connecté
@router.post("/devices", status_code=status.HTTP_201_CREATED)
def register_device(
    data: DeviceRegister,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notification_service.register_device(db, user, data.token, data.platform)


# N02 : retirer un téléphone (à la déconnexion)
@router.delete("/devices/{token}", status_code=status.HTTP_204_NO_CONTENT)
def unregister_device(
    token: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notification_service.unregister_device(db, user, token)


# N03 : mes notifications
@router.get("/notifications/me", response_model=NotificationListOut)
def my_notifications(
    unread_only: bool = False,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total = notification_service.list_for_user(
        db, user, unread_only, skip, limit
    )
    return {"items": items, "total": total}


# N04 : nombre de notifications non lues (pour le badge)
@router.get("/notifications/me/unread-count", response_model=UnreadCountOut)
def my_unread_count(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return {"count": notification_service.unread_count(db, user)}


# N05 : marquer une notification comme lue
@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def read_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return notification_service.mark_read(db, user, notification_id)


# N06 : tout marquer comme lu
@router.post("/notifications/read-all", response_model=UnreadCountOut)
def read_all_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return {"count": notification_service.mark_all_read(db, user)}