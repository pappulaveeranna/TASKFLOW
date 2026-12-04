from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import ProjectActivity, User
from app.schemas import ProjectActivityResponse
from app.services.authorization import (
    ProjectAuthorizationServiceError,
    ProjectNotAccessibleError,
    get_project_role,
)


class ProjectActivityNotFoundError(Exception):
    """Raised when a project is missing or inaccessible."""


class ProjectActivityServiceError(Exception):
    """Raised when project activity cannot be loaded."""


def record_activity(
    db: Session,
    *,
    project_id: int,
    actor_user_id: int,
    action: str,
    description: str,
    task_id: int | None = None,
) -> None:
    db.add(
        ProjectActivity(
            project_id=project_id,
            task_id=task_id,
            actor_user_id=actor_user_id,
            action=action,
            description=description,
        )
    )


def list_project_activities(
    db: Session,
    user_id: int,
    project_id: int,
    page: int,
    page_size: int,
) -> tuple[list[ProjectActivityResponse], int]:
    try:
        get_project_role(db, user_id, project_id)
    except ProjectNotAccessibleError as exc:
        raise ProjectActivityNotFoundError from exc
    except ProjectAuthorizationServiceError as exc:
        raise ProjectActivityServiceError from exc

    try:
        query = (
            select(ProjectActivity, User.name)
            .outerjoin(User, User.id == ProjectActivity.actor_user_id)
            .where(ProjectActivity.project_id == project_id)
        )
        total = db.scalar(
            select(func.count(ProjectActivity.id)).where(
                ProjectActivity.project_id == project_id
            )
        ) or 0
        rows = db.execute(
            query
            .order_by(ProjectActivity.created_at.desc(), ProjectActivity.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectActivityServiceError from exc

    return [
        ProjectActivityResponse(
            id=activity.id,
            project_id=activity.project_id,
            task_id=activity.task_id,
            actor_user_id=activity.actor_user_id,
            actor_name=actor_name,
            action=activity.action,
            description=activity.description,
            created_at=activity.created_at,
        )
        for activity, actor_name in rows
    ], total
