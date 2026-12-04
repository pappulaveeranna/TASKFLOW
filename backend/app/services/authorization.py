from sqlalchemy import and_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember


class ProjectNotAccessibleError(Exception):
    """Raised when a user is not a member of the requested project."""


class ProjectPermissionDeniedError(Exception):
    """Raised when a project role does not allow the requested operation."""


class ProjectAuthorizationServiceError(Exception):
    """Raised when project-role lookup fails."""


def get_project_role(db: Session, user_id: int, project_id: int) -> str:
    try:
        project = db.execute(
            select(Project.owner_id, ProjectMember.role)
            .outerjoin(
                ProjectMember,
                and_(
                    ProjectMember.project_id == Project.id,
                    ProjectMember.user_id == user_id,
                ),
            )
            .where(Project.id == project_id)
        ).one_or_none()
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectAuthorizationServiceError from exc

    if project is None:
        raise ProjectNotAccessibleError
    owner_id, membership_role = project
    if owner_id == user_id:
        return "OWNER"
    if membership_role is None:
        raise ProjectNotAccessibleError
    return membership_role


def require_project_role(
    db: Session,
    user_id: int,
    project_id: int,
    allowed_roles: set[str],
) -> str:
    role = get_project_role(db, user_id, project_id)
    if role not in allowed_roles:
        raise ProjectPermissionDeniedError
    return role
