from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models import Project, ProjectMember, Task
from app.schemas import (
    SortOrder,
    TaskCreate,
    TaskPriority,
    TaskSortBy,
    TaskStatus,
    TaskUpdate,
)
from app.services.authorization import (
    ProjectAuthorizationServiceError,
    ProjectNotAccessibleError,
    ProjectPermissionDeniedError,
    get_project_role,
    require_project_role,
)
from app.services.activity_service import record_activity
from app.services.notification_service import (
    NotificationServiceError,
    deliver_notification_emails,
    notify_task_assigned,
    notify_task_progress,
)


class TaskNotFoundError(Exception):
    """Raised when a task is missing or inaccessible to the current user."""


class TaskProjectNotFoundError(Exception):
    """Raised when a requested project is missing or inaccessible."""


class InvalidTaskAssigneeError(Exception):
    """Raised when the assignee is not a member of the task's project."""


class TaskPermissionDeniedError(Exception):
    """Raised when the user's project role does not allow the task operation."""


class TaskServiceError(Exception):
    """Raised when a task database operation fails."""


def _project_access(user_id: int):
    return or_(
        Project.owner_id == user_id,
        Project.memberships.any(ProjectMember.user_id == user_id),
    )


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc


def _validate_assignee(
    db: Session,
    project_id: int,
    assigned_to: int | None,
) -> None:
    if assigned_to is None:
        return
    try:
        member_id = db.scalar(
            select(ProjectMember.id).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == assigned_to,
            )
        )
        project = db.scalar(
            select(Project.owner_id).where(Project.id == project_id)
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc
    if member_id is None and project != assigned_to:
        raise InvalidTaskAssigneeError


def create_task(db: Session, user_id: int, task_data: TaskCreate) -> Task:
    try:
        require_project_role(
            db,
            user_id,
            task_data.project_id,
            {"OWNER", "TEAM_LEAD"},
        )
    except ProjectNotAccessibleError as exc:
        raise TaskProjectNotFoundError from exc
    except ProjectPermissionDeniedError as exc:
        raise TaskPermissionDeniedError from exc
    except ProjectAuthorizationServiceError as exc:
        raise TaskServiceError("Task database operation failed") from exc
    _validate_assignee(db, task_data.project_id, task_data.assigned_to)
    task = Task(**task_data.model_dump(), created_by=user_id)
    if task.status == "COMPLETED" or task.progress == 100:
        task.progress = 100
        task.status = "COMPLETED"
    if task.assigned_to is not None:
        task.assigned_at = func.current_timestamp()
    db.add(task)
    db.flush()
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor_user_id=user_id,
        action="task.created",
        description=f"Task '{task.title}' was created",
    )
    if task.assigned_to is not None:
        record_activity(
            db,
            project_id=task.project_id,
            task_id=task.id,
            actor_user_id=user_id,
            action="task.assigned",
            description=f"Task '{task.title}' was assigned",
        )
    try:
        notifications = notify_task_assigned(db, task, user_id)
    except NotificationServiceError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc
    _commit(db)
    deliver_notification_emails(db, notifications)
    try:
        db.refresh(task)
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc
    return task


def list_tasks(
    db: Session,
    user_id: int,
    search: str | None,
    project_id: int | None,
    task_status: TaskStatus | None,
    priority: TaskPriority | None,
    assigned_to: int | None,
    due_after: date | None,
    due_before: date | None,
    sort_by: TaskSortBy,
    sort_order: SortOrder,
    page: int,
    page_size: int,
) -> tuple[list[Task], int]:
    filters = [Task.project.has(_project_access(user_id))]
    if search:
        filters.append(Task.title.ilike(f"%{search.strip()}%"))
    if project_id is not None:
        filters.append(Task.project_id == project_id)
    if task_status is not None:
        filters.append(Task.status == task_status)
    if priority is not None:
        filters.append(Task.priority == priority)
    if assigned_to is not None:
        filters.append(Task.assigned_to == assigned_to)
    if due_after is not None:
        filters.append(Task.due_date >= due_after)
    if due_before is not None:
        filters.append(Task.due_date <= due_before)

    sort_column = getattr(Task, sort_by)
    order_expression = (
        sort_column.asc() if sort_order == "asc" else sort_column.desc()
    )
    try:
        total = db.scalar(select(func.count()).select_from(Task).where(*filters)) or 0
        tasks = db.scalars(
            select(Task)
            .options(
                selectinload(Task.project),
                selectinload(Task.assignee),
                selectinload(Task.creator),
            )
            .where(*filters)
            .order_by(order_expression, Task.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc
    return tasks, total


def list_my_tasks(
    db: Session,
    user_id: int,
    search: str | None,
    task_status: TaskStatus | None,
    priority: TaskPriority | None,
    due_after: date | None,
    due_before: date | None,
    sort_by: TaskSortBy,
    sort_order: SortOrder,
    page: int,
    page_size: int,
) -> tuple[list[Task], int]:
    return list_tasks(
        db=db,
        user_id=user_id,
        search=search,
        project_id=None,
        task_status=task_status,
        priority=priority,
        assigned_to=user_id,
        due_after=due_after,
        due_before=due_before,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


def get_task(db: Session, user_id: int, task_id: int) -> Task:
    try:
        task = db.scalar(
            select(Task).where(
                Task.id == task_id,
                Task.project.has(_project_access(user_id)),
            )
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc
    if task is None:
        raise TaskNotFoundError
    return task


def update_task(
    db: Session,
    user_id: int,
    task_id: int,
    task_data: TaskUpdate,
) -> Task:
    task = get_task(db, user_id, task_id)
    changes = task_data.model_dump(exclude_unset=True)
    try:
        role = get_project_role(db, user_id, task.project_id)
    except ProjectNotAccessibleError as exc:
        raise TaskNotFoundError from exc
    except ProjectAuthorizationServiceError as exc:
        raise TaskServiceError("Task database operation failed") from exc
    if role == "MEMBER":
        if task.assigned_to != user_id or not changes:
            raise TaskPermissionDeniedError
        if set(changes) - {"status", "progress"}:
            raise TaskPermissionDeniedError
    elif role not in {"OWNER", "TEAM_LEAD"}:
        raise TaskPermissionDeniedError
    previous_assignee = task.assigned_to
    previous_status = task.status
    previous_progress = task.progress
    if changes.get("status") == "COMPLETED":
        changes["progress"] = 100
    elif (
        "status" in changes
        and task.status == "COMPLETED"
        and "progress" not in changes
    ):
        changes["progress"] = 0
    elif (
        changes.get("progress") == 100
        and changes.get("status", task.status) != "COMPLETED"
    ):
        changes["status"] = "COMPLETED"
    if "assigned_to" in changes:
        if changes["assigned_to"] != task.assigned_to:
            task.assigned_at = (
                func.current_timestamp()
                if changes["assigned_to"] is not None
                else None
            )
        _validate_assignee(db, task.project_id, changes["assigned_to"])
    if changes.get("status") is not None and changes["status"] != task.status:
        new_status = changes["status"]
        record_activity(
            db,
            project_id=task.project_id,
            task_id=task.id,
            actor_user_id=user_id,
            action=(
                "task.completed"
                if new_status == "COMPLETED"
                else "task.status_changed"
            ),
            description=f"Task '{task.title}' status changed to {new_status}",
        )
    if (
        "assigned_to" in changes
        and changes["assigned_to"] is not None
        and changes["assigned_to"] != task.assigned_to
    ):
        record_activity(
            db,
            project_id=task.project_id,
            task_id=task.id,
            actor_user_id=user_id,
            action="task.assigned",
            description=f"Task '{task.title}' was assigned",
        )
    for field, value in changes.items():
        setattr(task, field, value)
    notifications = []
    try:
        if task.assigned_to is not None and task.assigned_to != previous_assignee:
            notifications.extend(notify_task_assigned(db, task, user_id))
        if task.status != previous_status or task.progress != previous_progress:
            notifications.extend(notify_task_progress(db, task, user_id))
    except NotificationServiceError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc
    _commit(db)
    deliver_notification_emails(db, notifications)
    try:
        db.refresh(task)
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskServiceError("Task database operation failed") from exc
    return task


def delete_task(db: Session, user_id: int, task_id: int) -> None:
    task = get_task(db, user_id, task_id)
    try:
        require_project_role(
            db,
            user_id,
            task.project_id,
            {"OWNER", "TEAM_LEAD"},
        )
    except ProjectNotAccessibleError as exc:
        raise TaskNotFoundError from exc
    except ProjectPermissionDeniedError as exc:
        raise TaskPermissionDeniedError from exc
    except ProjectAuthorizationServiceError as exc:
        raise TaskServiceError("Task database operation failed") from exc
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor_user_id=user_id,
        action="task.deleted",
        description=f"Task '{task.title}' was deleted",
    )
    db.delete(task)
    _commit(db)
