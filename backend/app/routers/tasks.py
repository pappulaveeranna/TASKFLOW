from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies import CurrentUser
from app.models import Task
from app.schemas import (
    SortOrder,
    TaskCommentCreate,
    TaskCommentListResponse,
    TaskCommentResponse,
    TaskCreate,
    TaskListResponse,
    TaskPriority,
    TaskResponse,
    TaskSortBy,
    TaskStatus,
    TaskUpdate,
)
from app.services import task_service
from app.services.task_service import (
    InvalidTaskAssigneeError,
    TaskNotFoundError,
    TaskPermissionDeniedError,
    TaskProjectNotFoundError,
    TaskServiceError,
)
from app.services.task_comment_service import (
    TaskCommentNotFoundError,
    TaskCommentParentError,
    TaskCommentServiceError,
    create_task_comment,
    list_task_comments,
)


router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _raise_service_error(exc: Exception) -> None:
    if isinstance(exc, (TaskNotFoundError, TaskProjectNotFoundError)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task or project not found",
        ) from exc
    if isinstance(exc, InvalidTaskAssigneeError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Assignee must be a member of the project",
        ) from exc
    if isinstance(exc, TaskPermissionDeniedError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your project role does not allow this task action",
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="A database error occurred",
    ) from exc


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    task_data: TaskCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Task:
    try:
        return task_service.create_task(db, current_user.id, task_data)
    except (
        TaskProjectNotFoundError,
        InvalidTaskAssigneeError,
        TaskPermissionDeniedError,
        TaskServiceError,
    ) as exc:
        _raise_service_error(exc)


@router.get("", response_model=TaskListResponse)
def list_tasks(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=200),
    project_id: int | None = Query(default=None, gt=0),
    task_status: Annotated[TaskStatus | None, Query(alias="status")] = None,
    priority: TaskPriority | None = None,
    assigned_to: int | None = Query(default=None, gt=0),
    due_after: date | None = None,
    due_before: date | None = None,
    sort_by: TaskSortBy = "created_at",
    sort_order: SortOrder = "desc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> TaskListResponse:
    try:
        tasks, total = task_service.list_tasks(
            db=db,
            user_id=current_user.id,
            search=search,
            project_id=project_id,
            task_status=task_status,
            priority=priority,
            assigned_to=assigned_to,
            due_after=due_after,
            due_before=due_before,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
    except TaskServiceError as exc:
        _raise_service_error(exc)
    return TaskListResponse(
        items=[TaskResponse.model_validate(task) for task in tasks],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/mine", response_model=TaskListResponse)
def list_my_tasks(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=200),
    task_status: Annotated[TaskStatus | None, Query(alias="status")] = None,
    priority: TaskPriority | None = None,
    due_after: date | None = None,
    due_before: date | None = None,
    sort_by: TaskSortBy = "created_at",
    sort_order: SortOrder = "desc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> TaskListResponse:
    try:
        tasks, total = task_service.list_my_tasks(
            db=db,
            user_id=current_user.id,
            search=search,
            task_status=task_status,
            priority=priority,
            due_after=due_after,
            due_before=due_before,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
    except TaskServiceError as exc:
        _raise_service_error(exc)
    return TaskListResponse(
        items=[TaskResponse.model_validate(task) for task in tasks],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{task_id}", response_model=TaskResponse)
def read_task(
    task_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Task:
    try:
        return task_service.get_task(db, current_user.id, task_id)
    except (TaskNotFoundError, TaskServiceError) as exc:
        _raise_service_error(exc)


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_data: TaskUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Task:
    try:
        return task_service.update_task(
            db,
            current_user.id,
            task_id,
            task_data,
        )
    except (
        TaskNotFoundError,
        TaskPermissionDeniedError,
        InvalidTaskAssigneeError,
        TaskServiceError,
    ) as exc:
        _raise_service_error(exc)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        task_service.delete_task(db, current_user.id, task_id)
    except (TaskNotFoundError, TaskPermissionDeniedError, TaskServiceError) as exc:
        _raise_service_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{task_id}/comments", response_model=TaskCommentListResponse)
def read_task_comments(
    task_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> TaskCommentListResponse:
    try:
        items = list_task_comments(db, current_user.id, task_id)
    except TaskCommentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        ) from exc
    except TaskCommentServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Task discussion could not be loaded",
        ) from exc
    return TaskCommentListResponse(items=items)


@router.post(
    "/{task_id}/comments",
    response_model=TaskCommentResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_task_comment(
    task_id: int,
    comment_data: TaskCommentCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> TaskCommentResponse:
    try:
        return create_task_comment(
            db,
            current_user.id,
            task_id,
            comment_data,
        )
    except TaskCommentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        ) from exc
    except TaskCommentParentError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Reply target must be an existing top-level comment on this task",
        ) from exc
    except TaskCommentServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Task discussion could not be saved",
        ) from exc
