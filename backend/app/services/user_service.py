from sqlalchemy import or_, select, union
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import Project, ProjectMember, User
from app.schemas import PasswordChange, UserUpdate


class UserNotFoundError(Exception):
    """Raised when a user no longer exists."""


class UserServiceError(Exception):
    """Raised when a user database operation fails."""


class InvalidCurrentPasswordError(Exception):
    """Raised when the supplied current password does not match."""


def get_user(db: Session, user_id: int) -> User:
    try:
        user = db.scalar(select(User).where(User.id == user_id))
    except SQLAlchemyError as exc:
        db.rollback()
        raise UserServiceError("User database operation failed") from exc
    if user is None:
        raise UserNotFoundError
    return user


def update_user(db: Session, user_id: int, changes: UserUpdate) -> User:
    user = get_user(db, user_id)
    user.name = changes.name
    try:
        db.commit()
        db.refresh(user)
    except SQLAlchemyError as exc:
        db.rollback()
        raise UserServiceError("User database operation failed") from exc
    return user


def update_user_photo(db: Session, user_id: int, photo_data: str) -> User:
    user = get_user(db, user_id)
    user.profile_photo = photo_data
    try:
        db.commit()
        db.refresh(user)
    except SQLAlchemyError as exc:
        db.rollback()
        raise UserServiceError("User database operation failed") from exc
    return user


def change_password(db: Session, user_id: int, changes: PasswordChange) -> None:
    user = get_user(db, user_id)
    if not verify_password(changes.current_password, user.hashed_password):
        raise InvalidCurrentPasswordError
    user.hashed_password = hash_password(changes.new_password)
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise UserServiceError("User database operation failed") from exc


def list_eligible_users(
    db: Session,
    current_user_id: int,
    search: str | None,
) -> list[User]:
    accessible_project_ids = select(Project.id).where(
        or_(
            Project.owner_id == current_user_id,
            Project.memberships.any(ProjectMember.user_id == current_user_id),
        )
    )
    eligible_user_ids = union(
        select(Project.owner_id.label("user_id")).where(
            Project.id.in_(accessible_project_ids)
        ),
        select(ProjectMember.user_id.label("user_id")).where(
            ProjectMember.project_id.in_(accessible_project_ids)
        ),
    )
    statement = select(User).where(User.id.in_(eligible_user_ids))
    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(
            or_(User.name.ilike(term), User.email.ilike(term))
        )
    try:
        return list(db.scalars(statement.order_by(User.name, User.id)).all())
    except SQLAlchemyError as exc:
        db.rollback()
        raise UserServiceError("User database operation failed") from exc
