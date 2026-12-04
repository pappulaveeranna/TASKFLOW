import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Notification, Project, ProjectMember, Task, TaskComment, User
from app.schemas import (
    MarkAllNotificationsReadResponse,
    NotificationListResponse,
    NotificationResponse,
)


logger = logging.getLogger(__name__)


def _project_access_filter(user_id: int):
    return or_(
        Notification.project_id.is_(None),
        exists(
            select(Project.id).where(
                Project.id == Notification.project_id,
                or_(
                    Project.owner_id == user_id,
                    Project.memberships.any(ProjectMember.user_id == user_id),
                ),
            )
        ),
    )


class NotificationNotFoundError(Exception):
    """Raised when a notification is missing or belongs to another user."""


class NotificationServiceError(Exception):
    """Raised when notification data cannot be read or written."""


def _queue(
    db: Session,
    *,
    recipient_ids: set[int],
    actor_user_id: int,
    project_id: int,
    task_id: int | None,
    kind: str,
    title: str,
    message: str,
) -> list[Notification]:
    notifications = [
        Notification(
            recipient_id=recipient_id,
            actor_user_id=actor_user_id,
            project_id=project_id,
            task_id=task_id,
            kind=kind,
            title=title[:150],
            message=message[:500],
        )
        for recipient_id in sorted(recipient_ids - {actor_user_id})
    ]
    db.add_all(notifications)
    return notifications


def notify_task_assigned(
    db: Session,
    task: Task,
    actor_user_id: int,
) -> list[Notification]:
    if task.assigned_to is None or task.assigned_to == actor_user_id:
        return []
    details = [
        f"Priority: {task.priority.title()}",
        f"Status: {task.status.replace('_', ' ').title()}",
        f"Progress: {task.progress}%",
    ]
    if task.due_date is not None:
        details.append(f"Due: {task.due_date.isoformat()}")
    if task.description and task.description.strip():
        description = " ".join(task.description.split())
        description_preview = description[:160]
        if len(description) > len(description_preview):
            description_preview += "..."
        details.append(f"Description: {description_preview}")
    return _queue(
        db,
        recipient_ids={task.assigned_to},
        actor_user_id=actor_user_id,
        project_id=task.project_id,
        task_id=task.id,
        kind="task.assigned",
        title="A task was assigned to you",
        message=f"{task.title} was assigned to you. {' | '.join(details)}",
    )


def notify_task_progress(
    db: Session,
    task: Task,
    actor_user_id: int,
) -> list[Notification]:
    try:
        project_owner_id = db.scalar(
            select(Project.owner_id).where(Project.id == task.project_id)
        )
        team_lead_ids = set(
            db.scalars(
                select(ProjectMember.user_id).where(
                    ProjectMember.project_id == task.project_id,
                    ProjectMember.role == "TEAM_LEAD",
                )
            ).all()
        )
        member_ids = set(
            db.scalars(
                select(ProjectMember.user_id).where(
                    ProjectMember.project_id == task.project_id
                )
            ).all()
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise NotificationServiceError from exc

    eligible_ids = member_ids | ({project_owner_id} if project_owner_id is not None else set())
    recipient_ids = ({task.created_by, *team_lead_ids} | {project_owner_id}) & eligible_ids
    return _queue(
        db,
        recipient_ids=recipient_ids,
        actor_user_id=actor_user_id,
        project_id=task.project_id,
        task_id=task.id,
        kind="task.progress",
        title="Task progress updated",
        message=(
            f"{task.title} is now {task.status.replace('_', ' ').title()} "
            f"({task.progress}% complete)."
        ),
    )


def notify_task_comment(
    db: Session,
    *,
    task: Task,
    actor_user_id: int,
    comment_author_name: str,
    is_reply: bool,
    body: str,
) -> list[Notification]:
    try:
        project_owner_id = db.scalar(
            select(Project.owner_id).where(Project.id == task.project_id)
        )
        team_lead_ids = set(
            db.scalars(
                select(ProjectMember.user_id).where(
                    ProjectMember.project_id == task.project_id,
                    ProjectMember.role == "TEAM_LEAD",
                )
            ).all()
        )
        comment_participant_ids = set(
            db.scalars(
                select(TaskComment.user_id).where(
                    TaskComment.task_id == task.id,
                    TaskComment.user_id.is_not(None),
                )
            ).all()
        )
        member_ids = set(
            db.scalars(
                select(ProjectMember.user_id).where(
                    ProjectMember.project_id == task.project_id
                )
            ).all()
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise NotificationServiceError from exc

    eligible_ids = member_ids | ({project_owner_id} if project_owner_id is not None else set())
    recipient_ids = (
        {task.created_by, *team_lead_ids, *comment_participant_ids, project_owner_id}
        & eligible_ids
    )
    if task.assigned_to in eligible_ids:
        recipient_ids.add(task.assigned_to)
    action = "replied to" if is_reply else "commented on"
    preview = body.strip().replace("\n", " ")[:180]
    return _queue(
        db,
        recipient_ids=recipient_ids,
        actor_user_id=actor_user_id,
        project_id=task.project_id,
        task_id=task.id,
        kind="task.comment",
        title=f"New {'reply' if is_reply else 'question'} on {task.title}",
        message=f"{comment_author_name} {action} {task.title}: {preview}",
    )


def deliver_notification_emails(
    db: Session,
    notifications: list[Notification],
) -> None:
    if not notifications or not settings.email_notifications_enabled:
        return

    if not settings.smtp_host or not settings.smtp_from_email:
        for notification in notifications:
            notification.email_status = "failed"
        logger.error(
            "Email notifications are enabled but SMTP_HOST or SMTP_FROM_EMAIL is missing"
        )
        _persist_email_statuses(db)
        return

    recipients = {
        user.id: user.email
        for user in db.scalars(
            select(User).where(
                User.id.in_({notification.recipient_id for notification in notifications})
            )
        ).all()
    }

    for notification in notifications:
        recipient = recipients.get(notification.recipient_id)
        if recipient is None:
            notification.email_status = "failed"
            continue
        message = EmailMessage()
        message["Subject"] = f"TaskFlow: {notification.title}"
        message["From"] = settings.smtp_from_email
        message["To"] = recipient
        message.set_content(notification.message)
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
                if settings.smtp_use_tls:
                    smtp.starttls()
                if settings.smtp_username:
                    password = (
                        settings.smtp_password.get_secret_value()
                        if settings.smtp_password is not None
                        else ""
                    )
                    smtp.login(settings.smtp_username, password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException, ValueError):
            notification.email_status = "failed"
            logger.exception(
                "Could not deliver TaskFlow notification email",
                extra={"notification_id": notification.id},
            )
        else:
            notification.email_status = "sent"

    _persist_email_statuses(db)


def _persist_email_statuses(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Could not save TaskFlow notification email statuses")


def list_notifications(
    db: Session,
    recipient_id: int,
    page: int,
    page_size: int,
) -> NotificationListResponse:
    try:
        filters = [
            Notification.recipient_id == recipient_id,
            _project_access_filter(recipient_id),
        ]
        total = db.scalar(
            select(func.count(Notification.id)).where(*filters)
        ) or 0
        unread_count = db.scalar(
            select(func.count(Notification.id)).where(
                *filters,
                Notification.read_at.is_(None),
            )
        ) or 0
        rows = db.execute(
            select(Notification, User.name)
            .outerjoin(User, User.id == Notification.actor_user_id)
            .where(*filters)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    except SQLAlchemyError as exc:
        db.rollback()
        raise NotificationServiceError from exc

    return NotificationListResponse(
        items=[
            NotificationResponse(
                id=notification.id,
                kind=notification.kind,
                title=notification.title,
                message=notification.message,
                actor_name=actor_name,
                project_id=notification.project_id,
                task_id=notification.task_id,
                email_status=notification.email_status,
                created_at=notification.created_at,
                read_at=notification.read_at,
            )
            for notification, actor_name in rows
        ],
        total=total,
        unread_count=unread_count,
        page=page,
        page_size=page_size,
    )


def mark_notification_read(
    db: Session,
    recipient_id: int,
    notification_id: int,
) -> NotificationResponse:
    try:
        row = db.execute(
            select(Notification, User.name)
            .outerjoin(User, User.id == Notification.actor_user_id)
            .where(
                Notification.id == notification_id,
                Notification.recipient_id == recipient_id,
                _project_access_filter(recipient_id),
            )
        ).first()
        if row is None:
            raise NotificationNotFoundError
        notification, actor_name = row
        if notification.read_at is None:
            notification.read_at = func.current_timestamp()
            db.commit()
            db.refresh(notification)
    except NotificationNotFoundError:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise NotificationServiceError from exc

    return NotificationResponse(
        id=notification.id,
        kind=notification.kind,
        title=notification.title,
        message=notification.message,
        actor_name=actor_name,
        project_id=notification.project_id,
        task_id=notification.task_id,
        email_status=notification.email_status,
        created_at=notification.created_at,
        read_at=notification.read_at,
    )


def mark_all_notifications_read(
    db: Session,
    recipient_id: int,
) -> MarkAllNotificationsReadResponse:
    try:
        result = db.execute(
            update(Notification)
            .where(
                Notification.recipient_id == recipient_id,
                Notification.read_at.is_(None),
                _project_access_filter(recipient_id),
            )
            .values(read_at=func.current_timestamp())
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise NotificationServiceError from exc
    return MarkAllNotificationsReadResponse(updated_count=result.rowcount or 0)
