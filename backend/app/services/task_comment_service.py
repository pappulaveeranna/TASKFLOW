from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import TaskComment, User
from app.schemas import TaskCommentCreate, TaskCommentResponse
from app.services.activity_service import record_activity
from app.services.notification_service import (
    NotificationServiceError,
    deliver_notification_emails,
    notify_task_comment,
)
from app.services.task_service import TaskNotFoundError, TaskServiceError, get_task


class TaskCommentNotFoundError(Exception):
    """Raised when a task is missing or inaccessible to the current user."""


class TaskCommentParentError(Exception):
    """Raised when a reply target is missing or is itself already a reply."""


class TaskCommentServiceError(Exception):
    """Raised when task discussion data cannot be read or written."""


def list_task_comments(
    db: Session,
    user_id: int,
    task_id: int,
) -> list[TaskCommentResponse]:
    try:
        get_task(db, user_id, task_id)
        rows = db.execute(
            select(TaskComment, User.name)
            .outerjoin(User, User.id == TaskComment.user_id)
            .where(TaskComment.task_id == task_id)
            .order_by(TaskComment.created_at.asc(), TaskComment.id.asc())
        ).all()
    except TaskNotFoundError as exc:
        raise TaskCommentNotFoundError from exc
    except TaskServiceError as exc:
        raise TaskCommentServiceError from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskCommentServiceError from exc

    return [
        TaskCommentResponse(
            id=comment.id,
            task_id=comment.task_id,
            author_id=comment.user_id,
            author_name=author_name,
            parent_comment_id=comment.parent_comment_id,
            body=comment.body,
            created_at=comment.created_at,
        )
        for comment, author_name in rows
    ]


def create_task_comment(
    db: Session,
    user_id: int,
    task_id: int,
    comment_data: TaskCommentCreate,
) -> TaskCommentResponse:
    try:
        task = get_task(db, user_id, task_id)
    except TaskNotFoundError as exc:
        raise TaskCommentNotFoundError from exc
    except TaskServiceError as exc:
        raise TaskCommentServiceError from exc

    parent = None
    if comment_data.parent_comment_id is not None:
        try:
            parent = db.scalar(
                select(TaskComment).where(
                    TaskComment.id == comment_data.parent_comment_id,
                    TaskComment.task_id == task_id,
                )
            )
        except SQLAlchemyError as exc:
            db.rollback()
            raise TaskCommentServiceError from exc
        if parent is None or parent.parent_comment_id is not None:
            raise TaskCommentParentError

    author = db.get(User, user_id)
    if author is None:
        raise TaskCommentServiceError

    comment = TaskComment(
        task_id=task.id,
        user_id=user_id,
        parent_comment_id=comment_data.parent_comment_id,
        body=comment_data.body,
    )
    db.add(comment)
    try:
        db.flush()
        record_activity(
            db,
            project_id=task.project_id,
            task_id=task.id,
            actor_user_id=user_id,
            action="task.comment.replied" if parent is not None else "task.comment.created",
            description=(
                f"{author.name} replied to the discussion on '{task.title}'"
                if parent is not None
                else f"{author.name} commented on '{task.title}'"
            ),
        )
        notifications = notify_task_comment(
            db,
            task=task,
            actor_user_id=user_id,
            comment_author_name=author.name,
            is_reply=parent is not None,
            body=comment.body,
        )
        db.commit()
        db.refresh(comment)
    except NotificationServiceError as exc:
        db.rollback()
        raise TaskCommentServiceError from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise TaskCommentServiceError from exc

    deliver_notification_emails(db, notifications)
    return TaskCommentResponse(
        id=comment.id,
        task_id=comment.task_id,
        author_id=comment.user_id,
        author_name=author.name,
        parent_comment_id=comment.parent_comment_id,
        body=comment.body,
        created_at=comment.created_at,
    )
