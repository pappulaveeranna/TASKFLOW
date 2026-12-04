from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models import Project, ProjectMember, User
from app.schemas import ProjectCreate, ProjectMemberCreate, ProjectStatus, ProjectUpdate
from app.schemas import ProjectMemberRoleUpdate
from app.services.activity_service import record_activity
from app.services.authorization import (
    ProjectAuthorizationServiceError,
    ProjectNotAccessibleError,
    ProjectPermissionDeniedError,
    require_project_role,
)


class ProjectNotFoundError(Exception):
    """Raised when a project is missing or not owned by the current user."""


class ProjectServiceError(Exception):
    """Raised when a project database operation fails."""


class ProjectMemberUserNotFound(Exception):
    """Raised when an owner tries to add an unregistered user."""


class ProjectMemberAlreadyExists(Exception):
    """Raised when a user is already a project member."""


class ProjectMemberNotFound(Exception):
    """Raised when a requested project membership does not exist."""


class ProjectOwnerMembershipConflict(Exception):
    """Raised when an operation would modify the project owner's role."""


class ProjectPermissionDenied(Exception):
    """Raised when the user's project role does not allow the operation."""


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc


def _assert_project_key_available(
    db: Session,
    project_key: str | None,
    project_id: int | None = None,
) -> None:
    if project_key is None:
        return
    query = select(Project.id).where(Project.project_key == project_key)
    if project_id is not None:
        query = query.where(Project.id != project_id)
    try:
        if db.scalar(query) is not None:
            raise ProjectKeyAlreadyExists
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc


class ProjectKeyAlreadyExists(Exception):
    """Raised when a project key is already in use."""


class ProjectDateRangeInvalid(Exception):
    """Raised when the target date is before the project start date."""


def create_project(db: Session, owner: User, project_data: ProjectCreate) -> Project:
    _assert_project_key_available(db, project_data.project_key)
    project = Project(owner_id=owner.id, **project_data.model_dump())
    project.memberships.append(
        ProjectMember(user_id=owner.id, role="OWNER")
    )
    db.add(project)
    db.flush()
    record_activity(
        db,
        project_id=project.id,
        actor_user_id=owner.id,
        action="project.created",
        description=f"{owner.name} created the project",
    )
    _commit(db)
    try:
        db.refresh(project)
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc
    return project


def list_projects(
    db: Session,
    owner_id: int,
    search: str | None,
    status: ProjectStatus | None,
    page: int,
    page_size: int,
) -> tuple[list[Project], int]:
    filters = [
        or_(
            Project.owner_id == owner_id,
            Project.memberships.any(ProjectMember.user_id == owner_id),
        )
    ]
    if search:
        filters.append(Project.name.ilike(f"%{search.strip()}%"))
    if status is not None:
        filters.append(Project.status == status)

    try:
        total = db.scalar(select(func.count()).select_from(Project).where(*filters)) or 0
        projects = db.scalars(
            select(Project)
            .options(selectinload(Project.owner))
            .where(*filters)
            .order_by(Project.created_at.desc(), Project.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc
    return projects, total


def get_project(db: Session, user_id: int, project_id: int) -> Project:
    try:
        project = db.scalar(
            select(Project).where(
                Project.id == project_id,
                or_(
                    Project.owner_id == user_id,
                    Project.memberships.any(ProjectMember.user_id == user_id),
                ),
            ).options(selectinload(Project.owner))
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc
    if project is None:
        raise ProjectNotFoundError
    return project


def _get_owned_project(db: Session, owner_id: int, project_id: int) -> Project:
    try:
        require_project_role(db, owner_id, project_id, {"OWNER"})
        project = db.scalar(select(Project).where(Project.id == project_id))
    except ProjectNotAccessibleError as exc:
        raise ProjectNotFoundError from exc
    except ProjectPermissionDeniedError as exc:
        raise ProjectPermissionDenied from exc
    except ProjectAuthorizationServiceError as exc:
        raise ProjectServiceError("Project database operation failed") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc
    if project is None:
        raise ProjectNotFoundError
    return project


def add_project_member(
    db: Session,
    owner_id: int,
    project_id: int,
    member_data: ProjectMemberCreate,
) -> ProjectMember:
    project = _get_owned_project(db, owner_id, project_id)
    try:
        user = db.scalar(select(User).where(User.email == member_data.email))
        if user is None:
            raise ProjectMemberUserNotFound
        existing_member = db.scalar(
            select(ProjectMember.id).where(
                ProjectMember.project_id == project.id,
                ProjectMember.user_id == user.id,
            )
        )
        if existing_member is not None:
            raise ProjectMemberAlreadyExists

        membership = ProjectMember(
            project_id=project.id,
            user_id=user.id,
            role="MEMBER",
        )
        db.add(membership)
        db.flush()
        record_activity(
            db,
            project_id=project.id,
            actor_user_id=owner_id,
            action="member.added",
            description=f"{user.name} was added to the project",
        )
        try:
            db.commit()
            db.refresh(membership)
        except IntegrityError as exc:
            db.rollback()
            exists = db.scalar(
                select(ProjectMember.id).where(
                    ProjectMember.project_id == project.id,
                    ProjectMember.user_id == user.id,
                )
            )
            if exists is not None:
                raise ProjectMemberAlreadyExists from exc
            raise ProjectServiceError("Project database operation failed") from exc
        return membership
    except (
        ProjectMemberUserNotFound,
        ProjectMemberAlreadyExists,
        ProjectPermissionDenied,
        ProjectServiceError,
    ):
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc


def list_project_members(
    db: Session,
    user_id: int,
    project_id: int,
) -> list[ProjectMember]:
    get_project(db, user_id, project_id)
    try:
        return db.scalars(
            select(ProjectMember)
            .options(selectinload(ProjectMember.user))
            .where(ProjectMember.project_id == project_id)
            .order_by(ProjectMember.joined_at, ProjectMember.id)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc


def list_eligible_project_users(
    db: Session,
    owner_id: int,
    project_id: int,
    search: str | None,
    page: int,
    page_size: int,
) -> tuple[list[User], int]:
    project = _get_owned_project(db, owner_id, project_id)
    filters = [
        ~User.project_memberships.any(
            ProjectMember.project_id == project.id
        )
    ]
    if search and search.strip():
        escaped_search = (
            search.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        search_pattern = f"%{escaped_search}%"
        filters.append(
            or_(
                User.name.ilike(search_pattern, escape="\\"),
                User.email.ilike(search_pattern, escape="\\"),
            )
        )
    try:
        total = db.scalar(
            select(func.count(User.id)).where(*filters)
        ) or 0
        users = db.scalars(
            select(User)
            .where(*filters)
            .order_by(User.name, User.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc
    return users, total


def remove_project_member(
    db: Session,
    owner_id: int,
    project_id: int,
    user_id: int,
) -> None:
    project = _get_owned_project(db, owner_id, project_id)
    try:
        membership = db.scalar(
            select(ProjectMember).where(
                ProjectMember.project_id == project.id,
                ProjectMember.user_id == user_id,
            )
        )
        if membership is None:
            raise ProjectMemberNotFound
        if user_id == project.owner_id:
            raise ProjectOwnerMembershipConflict
        record_activity(
            db,
            project_id=project.id,
            actor_user_id=owner_id,
            action="member.removed",
            description=f"{membership.user.name} was removed from the project",
        )
        db.delete(membership)
        _commit(db)
    except (ProjectMemberNotFound, ProjectOwnerMembershipConflict):
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc


def update_project_member_role(
    db: Session,
    owner_id: int,
    project_id: int,
    user_id: int,
    role_data: ProjectMemberRoleUpdate,
) -> ProjectMember:
    try:
        project = db.scalar(
            select(Project)
            .where(Project.id == project_id)
            .with_for_update()
        )
        if project is None:
            raise ProjectNotFoundError
        require_project_role(db, owner_id, project_id, {"OWNER"})
        membership = db.scalar(
            select(ProjectMember)
            .where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
            )
            .with_for_update()
        )
        if membership is None:
            raise ProjectMemberNotFound
        if user_id == project.owner_id:
            raise ProjectOwnerMembershipConflict

        if role_data.role == "TEAM_LEAD":
            current_leads = db.scalars(
                select(ProjectMember)
                .where(
                    ProjectMember.project_id == project_id,
                    ProjectMember.role == "TEAM_LEAD",
                )
                .with_for_update()
            ).all()
            for current_lead in current_leads:
                if current_lead.user_id != user_id:
                    current_lead.role = "MEMBER"
        previous_role = membership.role
        membership.role = role_data.role
        record_activity(
            db,
            project_id=project_id,
            actor_user_id=owner_id,
            action=(
                "team_lead.assigned"
                if role_data.role == "TEAM_LEAD"
                else "team_lead.removed"
                if previous_role == "TEAM_LEAD"
                else "member.role_changed"
            ),
            description=(
                f"{membership.user.name} role changed from "
                f"{previous_role} to {role_data.role}"
            ),
        )
        db.commit()
        db.refresh(membership)
        return membership
    except (
        ProjectNotFoundError,
        ProjectMemberNotFound,
        ProjectOwnerMembershipConflict,
    ):
        raise
    except ProjectNotAccessibleError as exc:
        raise ProjectNotFoundError from exc
    except ProjectPermissionDeniedError as exc:
        raise ProjectPermissionDenied from exc
    except ProjectAuthorizationServiceError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc


def update_project(
    db: Session,
    owner_id: int,
    project_id: int,
    project_data: ProjectUpdate,
) -> Project:
    project = _get_owned_project(db, owner_id, project_id)
    changes = project_data.model_dump(exclude_unset=True)
    start_date = changes.get("start_date", project.start_date)
    deadline = changes.get("deadline", project.deadline)
    if deadline is not None and deadline < start_date:
        raise ProjectDateRangeInvalid
    _assert_project_key_available(
        db,
        changes.get("project_key"),
        project_id=project.id,
    )
    for field, value in changes.items():
        setattr(project, field, value)
    _commit(db)
    try:
        db.refresh(project)
    except SQLAlchemyError as exc:
        db.rollback()
        raise ProjectServiceError("Project database operation failed") from exc
    return project


def delete_project(db: Session, owner_id: int, project_id: int) -> None:
    project = _get_owned_project(db, owner_id, project_id)
    db.delete(project)
    _commit(db)
