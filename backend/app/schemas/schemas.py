from datetime import date, datetime
import base64
import binascii
import re
from typing import Literal, Self

from pydantic import (
    AliasPath,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


ProjectStatus = Literal["Active", "Completed", "On Hold"]
ProjectRole = Literal["OWNER", "TEAM_LEAD", "MEMBER"]
TaskPriority = Literal["LOW", "MEDIUM", "HIGH"]
TaskStatus = Literal["TODO", "IN_PROGRESS", "COMPLETED"]
TaskSortBy = Literal[
    "id",
    "title",
    "status",
    "priority",
    "due_date",
    "created_at",
    "progress",
]
SortOrder = Literal["asc", "desc"]


class RequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserCreate(RequestSchema):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserLogin(RequestSchema):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    profile_photo: str | None = None
    created_at: datetime


class UserSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    created_at: datetime


class UserUpdate(RequestSchema):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value


class UserPhotoUpdate(RequestSchema):
    photo_data: str = Field(max_length=1_398_127)

    @field_validator("photo_data")
    @classmethod
    def validate_photo_data(cls, value: str) -> str:
        match = re.fullmatch(
            r"data:image/(jpeg|png|gif);base64,([A-Za-z0-9+/]*={0,2})",
            value,
        )
        if match is None:
            raise ValueError("Photo must be a JPEG, PNG, or GIF image")

        try:
            image = base64.b64decode(match.group(2), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Photo data is invalid") from exc

        if len(image) > 1_048_576:
            raise ValueError("Photo must be no larger than 1 MB")

        image_type = match.group(1)
        if image_type == "jpeg":
            valid_signature = image.startswith(b"\xff\xd8\xff")
        elif image_type == "png":
            valid_signature = image.startswith(b"\x89PNG\r\n\x1a\n")
        else:
            valid_signature = image.startswith((b"GIF87a", b"GIF89a"))
        if not valid_signature:
            raise ValueError("Photo content does not match its file type")
        return value


class PasswordChange(RequestSchema):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserResponse


class ProjectCreate(RequestSchema):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: ProjectStatus = "Active"
    start_date: date = Field(default_factory=date.today)
    deadline: date | None = None
    project_key: str | None = Field(default=None, max_length=20)
    priority: TaskPriority = "MEDIUM"
    category: str | None = Field(default=None, max_length=100)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value

    @field_validator("project_key", mode="before")
    @classmethod
    def normalize_project_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if not value:
            return None
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]{1,19}", value):
            raise ValueError(
                "Project key must start with a letter and contain 2-20 "
                "letters, numbers, underscores, or hyphens"
            )
        return value

    @model_validator(mode="after")
    def deadline_cannot_precede_start(self) -> Self:
        if self.deadline is not None and self.deadline < self.start_date:
            raise ValueError("Deadline cannot be earlier than the start date")
        return self


class ProjectUpdate(RequestSchema):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: ProjectStatus | None = None
    start_date: date | None = None
    deadline: date | None = None
    project_key: str | None = Field(default=None, max_length=20)
    priority: TaskPriority | None = None
    category: str | None = Field(default=None, max_length=100)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Name cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value

    @field_validator("status")
    @classmethod
    def status_cannot_be_null(cls, value: ProjectStatus | None) -> ProjectStatus:
        if value is None:
            raise ValueError("Status cannot be null")
        return value

    @field_validator("start_date")
    @classmethod
    def start_date_cannot_be_null(cls, value: date | None) -> date:
        if value is None:
            raise ValueError("Start date cannot be null")
        return value

    @field_validator("priority")
    @classmethod
    def project_priority_cannot_be_null(
        cls,
        value: TaskPriority | None,
    ) -> TaskPriority:
        if value is None:
            raise ValueError("Priority cannot be null")
        return value

    @field_validator("project_key", mode="before")
    @classmethod
    def normalize_project_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if not value:
            return None
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]{1,19}", value):
            raise ValueError(
                "Project key must start with a letter and contain 2-20 "
                "letters, numbers, underscores, or hyphens"
            )
        return value


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    project_key: str | None
    owner_id: int
    owner_name: str = Field(validation_alias=AliasPath("owner", "name"))
    status: ProjectStatus
    start_date: date
    deadline: date | None
    priority: TaskPriority
    category: str | None
    created_at: datetime


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    page: int
    page_size: int


class ProjectMemberCreate(RequestSchema):
    email: EmailStr = Field(max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ProjectMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    user_id: int
    name: str
    email: str
    role: ProjectRole
    joined_at: datetime


class ProjectMemberRoleUpdate(RequestSchema):
    role: Literal["TEAM_LEAD", "MEMBER"]


class ProjectEligibleUserResponse(BaseModel):
    id: int
    name: str
    email: str


class ProjectEligibleUsersResponse(BaseModel):
    items: list[ProjectEligibleUserResponse]
    total: int
    page: int
    page_size: int


class TaskCreate(RequestSchema):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    project_id: int = Field(gt=0)
    assigned_to: int | None = Field(default=None, gt=0)
    priority: TaskPriority = "MEDIUM"
    status: TaskStatus = "TODO"
    due_date: date | None = None
    progress: int = Field(default=0, ge=0, le=100)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be blank")
        return value


class TaskUpdate(RequestSchema):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    assigned_to: int | None = Field(default=None, gt=0)
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    due_date: date | None = None
    progress: int | None = Field(default=None, ge=0, le=100)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Title cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be blank")
        return value

    @field_validator("status")
    @classmethod
    def status_cannot_be_null(cls, value: TaskStatus | None) -> TaskStatus:
        if value is None:
            raise ValueError("Status cannot be null")
        return value

    @field_validator("priority")
    @classmethod
    def priority_cannot_be_null(cls, value: TaskPriority | None) -> TaskPriority:
        if value is None:
            raise ValueError("Priority cannot be null")
        return value

    @field_validator("progress")
    @classmethod
    def progress_cannot_be_null(cls, value: int | None) -> int:
        if value is None:
            raise ValueError("Progress cannot be null")
        return value


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    project_id: int
    project_name: str = Field(validation_alias=AliasPath("project", "name"))
    assigned_to: int | None
    assigned_to_name: str | None = Field(
        default=None,
        validation_alias=AliasPath("assignee", "name"),
    )
    assigned_to_email: str | None = Field(
        default=None,
        validation_alias=AliasPath("assignee", "email"),
    )
    assigned_at: datetime | None
    created_by: int
    created_by_name: str = Field(validation_alias=AliasPath("creator", "name"))
    priority: TaskPriority
    status: TaskStatus
    due_date: date | None
    progress: int
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    total: int
    page: int
    page_size: int


class ProjectProgressResponse(BaseModel):
    project_id: int
    name: str
    total_tasks: int
    completed_tasks: int
    completion_percentage: float


class DashboardStatsResponse(BaseModel):
    total_accessible_projects: int
    owned_projects: int
    member_projects: int
    my_assigned_tasks: int
    active_projects: int
    total_accessible_tasks: int
    todo_tasks: int
    in_progress_tasks: int
    completed_tasks: int
    overdue_tasks: int
    completion_percentage: float
    tasks_by_priority: dict[TaskPriority, int]
    tasks_by_status: dict[TaskStatus, int]
    project_progress: list[ProjectProgressResponse]


class ProjectWorkloadMemberResponse(BaseModel):
    user_id: int
    name: str
    email: str
    role: ProjectRole
    total_assigned_tasks: int
    todo_tasks: int
    in_progress_tasks: int
    completed_tasks: int
    overdue_tasks: int
    completion_percentage: float


class ProjectWorkloadResponse(BaseModel):
    project_id: int
    project_name: str
    members: list[ProjectWorkloadMemberResponse]


class ProjectActivityResponse(BaseModel):
    id: int
    project_id: int
    task_id: int | None
    actor_user_id: int | None
    actor_name: str | None
    action: str
    description: str
    created_at: datetime


class ProjectActivityListResponse(BaseModel):
    items: list[ProjectActivityResponse]
    total: int
    page: int
    page_size: int


class TaskCommentCreate(RequestSchema):
    body: str = Field(min_length=1, max_length=5000)
    parent_comment_id: int | None = Field(default=None, gt=0)

    @field_validator("body")
    @classmethod
    def body_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Comment cannot be blank")
        return value


class TaskCommentResponse(BaseModel):
    id: int
    task_id: int
    author_id: int | None
    author_name: str | None
    parent_comment_id: int | None
    body: str
    created_at: datetime


class TaskCommentListResponse(BaseModel):
    items: list[TaskCommentResponse]


class NotificationResponse(BaseModel):
    id: int
    kind: Literal["task.assigned", "task.progress", "task.comment"]
    title: str
    message: str
    actor_name: str | None
    project_id: int | None
    task_id: int | None
    email_status: Literal["not_configured", "sent", "failed"]
    created_at: datetime
    read_at: datetime | None


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int
    page: int
    page_size: int


class MarkAllNotificationsReadResponse(BaseModel):
    updated_count: int
