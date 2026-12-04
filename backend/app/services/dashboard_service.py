from datetime import date

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, Task, User
from app.schemas import (
    DashboardStatsResponse,
    ProjectWorkloadMemberResponse,
    ProjectWorkloadResponse,
    ProjectProgressResponse,
    TaskPriority,
    TaskStatus,
)
from app.services.authorization import (
    ProjectAuthorizationServiceError,
    ProjectNotAccessibleError,
    ProjectPermissionDeniedError,
    require_project_role,
)


class DashboardServiceError(Exception):
    """Raised when a dashboard aggregate query fails."""


class ProjectWorkloadNotFoundError(Exception):
    """Raised when a project is missing or inaccessible."""


class ProjectWorkloadPermissionDeniedError(Exception):
    """Raised when the user's role cannot read team workload."""


def _accessible_projects(user_id: int):
    return or_(
        Project.owner_id == user_id,
        Project.memberships.any(ProjectMember.user_id == user_id),
    )


def get_dashboard_stats(db: Session, user_id: int) -> DashboardStatsResponse:
    today = date.today()
    priority_counts: dict[TaskPriority, int] = {
        "LOW": 0,
        "MEDIUM": 0,
        "HIGH": 0,
    }
    status_counts: dict[TaskStatus, int] = {
        "TODO": 0,
        "IN_PROGRESS": 0,
        "COMPLETED": 0,
    }

    try:
        project_total, active_projects = db.execute(
            select(
                func.count(Project.id),
                func.coalesce(
                    func.sum(case((Project.status == "Active", 1), else_=0)),
                    0,
                ),
            ).where(_accessible_projects(user_id))
        ).one()
        owned_projects = db.scalar(
            select(func.count(Project.id)).where(Project.owner_id == user_id)
        ) or 0
        member_projects = db.scalar(
            select(func.count(ProjectMember.id))
            .join(Project, Project.id == ProjectMember.project_id)
            .where(
                ProjectMember.user_id == user_id,
                ProjectMember.role != "OWNER",
            )
        ) or 0
        my_assigned_tasks = db.scalar(
            select(func.count(Task.id))
            .join(Task.project)
            .where(
                Task.assigned_to == user_id,
                _accessible_projects(user_id),
            )
        ) or 0

        task_total, todo_tasks, in_progress_tasks, completed_tasks, overdue_tasks = (
            db.execute(
                select(
                    func.count(Task.id),
                    func.coalesce(
                        func.sum(case((Task.status == "TODO", 1), else_=0)),
                        0,
                    ),
                    func.coalesce(
                        func.sum(case((Task.status == "IN_PROGRESS", 1), else_=0)),
                        0,
                    ),
                    func.coalesce(
                        func.sum(case((Task.status == "COMPLETED", 1), else_=0)),
                        0,
                    ),
                    func.coalesce(
                        func.sum(
                            case(
                                (
                                    (Task.due_date < today)
                                    & (Task.status != "COMPLETED"),
                                    1,
                                ),
                                else_=0,
                            )
                        ),
                        0,
                    ),
                )
                .join(Task.project)
                .where(_accessible_projects(user_id))
            ).one()
        )

        for priority, count in db.execute(
            select(Task.priority, func.count(Task.id))
            .join(Task.project)
            .where(_accessible_projects(user_id))
            .group_by(Task.priority)
        ):
            if priority in priority_counts:
                priority_counts[priority] = count

        for task_status, count in db.execute(
            select(Task.status, func.count(Task.id))
            .join(Task.project)
            .where(_accessible_projects(user_id))
            .group_by(Task.status)
        ):
            if task_status in status_counts:
                status_counts[task_status] = count

        progress_rows = db.execute(
            select(
                Project.id,
                Project.name,
                func.count(Task.id),
                func.coalesce(
                    func.sum(case((Task.status == "COMPLETED", 1), else_=0)),
                    0,
                ),
            )
            .outerjoin(Task, Task.project_id == Project.id)
            .where(_accessible_projects(user_id))
            .group_by(Project.id, Project.name)
            .order_by(Project.name, Project.id)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise DashboardServiceError("Dashboard database query failed") from exc

    progress = [
        ProjectProgressResponse(
            project_id=project_id,
            name=name,
            total_tasks=total,
            completed_tasks=completed,
            completion_percentage=round((completed / total) * 100, 2) if total else 0,
        )
        for project_id, name, total, completed in progress_rows
    ]
    completion_percentage = (
        round((completed_tasks / task_total) * 100, 2) if task_total else 0
    )
    return DashboardStatsResponse(
        total_accessible_projects=project_total,
        owned_projects=owned_projects,
        member_projects=member_projects,
        my_assigned_tasks=my_assigned_tasks,
        active_projects=active_projects,
        total_accessible_tasks=task_total,
        todo_tasks=todo_tasks,
        in_progress_tasks=in_progress_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,
        completion_percentage=completion_percentage,
        tasks_by_priority=priority_counts,
        tasks_by_status=status_counts,
        project_progress=progress,
    )


def get_project_workload(
    db: Session,
    user_id: int,
    project_id: int,
) -> ProjectWorkloadResponse:
    try:
        require_project_role(
            db,
            user_id,
            project_id,
            {"OWNER", "TEAM_LEAD"},
        )
    except ProjectNotAccessibleError as exc:
        raise ProjectWorkloadNotFoundError from exc
    except ProjectPermissionDeniedError as exc:
        raise ProjectWorkloadPermissionDeniedError from exc
    except ProjectAuthorizationServiceError as exc:
        raise DashboardServiceError("Project workload authorization failed") from exc

    today = date.today()
    try:
        project_name = db.scalar(
            select(Project.name).where(Project.id == project_id)
        )
        rows = db.execute(
            select(
                ProjectMember.user_id,
                User.name,
                User.email,
                ProjectMember.role,
                func.count(Task.id),
                func.coalesce(
                    func.sum(case((Task.status == "TODO", 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(case((Task.status == "IN_PROGRESS", 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(case((Task.status == "COMPLETED", 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                (Task.due_date < today)
                                & (Task.status != "COMPLETED"),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
            )
            .join(User, User.id == ProjectMember.user_id)
            .outerjoin(
                Task,
                and_(
                    Task.project_id == ProjectMember.project_id,
                    Task.assigned_to == ProjectMember.user_id,
                ),
            )
            .where(ProjectMember.project_id == project_id)
            .group_by(
                ProjectMember.user_id,
                User.name,
                User.email,
                ProjectMember.role,
            )
            .order_by(User.name, ProjectMember.user_id)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise DashboardServiceError("Project workload query failed") from exc

    if project_name is None:
        raise ProjectWorkloadNotFoundError
    members = [
        ProjectWorkloadMemberResponse(
            user_id=member_id,
            name=name,
            email=email,
            role=role,
            total_assigned_tasks=total,
            todo_tasks=todo,
            in_progress_tasks=in_progress,
            completed_tasks=completed,
            overdue_tasks=overdue,
            completion_percentage=(
                round(completed / total * 100, 2) if total else 0
            ),
        )
        for (
            member_id,
            name,
            email,
            role,
            total,
            todo,
            in_progress,
            completed,
            overdue,
        ) in rows
    ]
    return ProjectWorkloadResponse(
        project_id=project_id,
        project_name=project_name,
        members=members,
    )
