from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies import CurrentUser
from app.schemas import (
    MarkAllNotificationsReadResponse,
    NotificationListResponse,
    NotificationResponse,
)
from app.services.notification_service import (
    NotificationNotFoundError,
    NotificationServiceError,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)


router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _raise_notification_error(exc: Exception) -> None:
    if isinstance(exc, NotificationNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Notifications are temporarily unavailable",
    ) from exc


@router.get("", response_model=NotificationListResponse)
def read_notifications(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> NotificationListResponse:
    try:
        return list_notifications(db, current_user.id, page, page_size)
    except NotificationServiceError as exc:
        _raise_notification_error(exc)


@router.patch(
    "/read-all",
    response_model=MarkAllNotificationsReadResponse,
)
def read_all_notifications(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> MarkAllNotificationsReadResponse:
    try:
        return mark_all_notifications_read(db, current_user.id)
    except NotificationServiceError as exc:
        _raise_notification_error(exc)


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
)
def read_notification(
    notification_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> NotificationResponse:
    try:
        return mark_notification_read(db, current_user.id, notification_id)
    except (NotificationNotFoundError, NotificationServiceError) as exc:
        _raise_notification_error(exc)
