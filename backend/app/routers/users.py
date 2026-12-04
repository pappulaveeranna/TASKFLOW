from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies import CurrentUser
from app.models import User
from app.schemas import (
    PasswordChange,
    UserPhotoUpdate,
    UserResponse,
    UserSummaryResponse,
    UserUpdate,
)
from app.services import user_service
from app.services.user_service import (
    InvalidCurrentPasswordError,
    UserNotFoundError,
    UserServiceError,
)


router = APIRouter(prefix="/api/users", tags=["users"])


def _raise_service_error(exc: Exception) -> None:
    if isinstance(exc, UserNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="A database error occurred",
    ) from exc


@router.get("/me", response_model=UserResponse)
def read_current_user(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    try:
        return user_service.get_user(db, current_user.id)
    except (UserNotFoundError, UserServiceError) as exc:
        _raise_service_error(exc)


@router.put("/me", response_model=UserResponse)
def update_current_user(
    user_data: UserUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    try:
        return user_service.update_user(db, current_user.id, user_data)
    except (UserNotFoundError, UserServiceError) as exc:
        _raise_service_error(exc)


@router.put("/me/photo", response_model=UserResponse)
def update_current_user_photo(
    photo_data: UserPhotoUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    try:
        return user_service.update_user_photo(
            db,
            current_user.id,
            photo_data.photo_data,
        )
    except (UserNotFoundError, UserServiceError) as exc:
        _raise_service_error(exc)


@router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_current_user_password(
    password_data: PasswordChange,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    try:
        user_service.change_password(db, current_user.id, password_data)
    except InvalidCurrentPasswordError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        ) from exc
    except (UserNotFoundError, UserServiceError) as exc:
        _raise_service_error(exc)


@router.get("", response_model=list[UserSummaryResponse])
def list_eligible_users(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=100),
) -> list[User]:
    try:
        return user_service.list_eligible_users(db, current_user.id, search)
    except UserServiceError as exc:
        _raise_service_error(exc)
