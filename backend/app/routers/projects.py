from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies import CurrentUser
from app.models import Project, ProjectMember
from app.schemas import (
    ProjectActivityResponse,
    ProjectActivityListResponse,
    ProjectCreate,
    ProjectEligibleUserResponse,
    ProjectEligibleUsersResponse,
    ProjectListResponse,
    ProjectMemberCreate,
    ProjectMemberRoleUpdate,
    ProjectMemberResponse,
    ProjectResponse,
    ProjectStatus,
    ProjectUpdate,
    ProjectWorkloadResponse,
)
from app.services import project_service
from app.services.activity_service import (
    ProjectActivityNotFoundError,
    ProjectActivityServiceError,
    list_project_activities,
)
from app.services.dashboard_service import (
    DashboardServiceError,
    ProjectWorkloadNotFoundError,
    ProjectWorkloadPermissionDeniedError,
    get_project_workload,
)
from app.services.project_service import (
    ProjectMemberAlreadyExists,
    ProjectMemberNotFound,
    ProjectMemberUserNotFound,
    ProjectDateRangeInvalid,
    ProjectKeyAlreadyExists,
    ProjectNotFoundError,
    ProjectOwnerMembershipConflict,
    ProjectPermissionDenied,
    ProjectServiceError,
)


router = APIRouter(prefix="/api/projects", tags=["projects"])


def _raise_service_error(exc: Exception) -> None:
    if isinstance(exc, ProjectNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from exc
    if isinstance(exc, ProjectPermissionDenied):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your project role does not allow this action",
        ) from exc
    if isinstance(exc, ProjectMemberUserNotFound):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registered user not found",
        ) from exc
    if isinstance(exc, ProjectMemberAlreadyExists):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a project member",
        ) from exc
    if isinstance(exc, ProjectKeyAlreadyExists):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project key is already in use",
        ) from exc
    if isinstance(exc, ProjectDateRangeInvalid):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Deadline cannot be earlier than the start date",
        ) from exc
    if isinstance(exc, ProjectMemberNotFound):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found",
        ) from exc
    if isinstance(exc, ProjectOwnerMembershipConflict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The project owner's role or membership cannot be changed",
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="A database error occurred",
    ) from exc


def _member_response(membership: ProjectMember) -> ProjectMemberResponse:
    return ProjectMemberResponse(
        id=membership.id,
        project_id=membership.project_id,
        user_id=membership.user_id,
        name=membership.user.name,
        email=membership.user.email,
        role=membership.role,
        joined_at=membership.joined_at,
    )


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    project_data: ProjectCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Project:
    try:
        return project_service.create_project(db, current_user, project_data)
    except (
        ProjectServiceError,
        ProjectKeyAlreadyExists,
        ProjectDateRangeInvalid,
    ) as exc:
        _raise_service_error(exc)


@router.get("", response_model=ProjectListResponse)
def list_projects(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=150),
    project_status: Annotated[
        ProjectStatus | None,
        Query(alias="status"),
    ] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ProjectListResponse:
    try:
        projects, total = project_service.list_projects(
            db,
            current_user.id,
            search,
            project_status,
            page,
            page_size,
        )
    except ProjectServiceError as exc:
        _raise_service_error(exc)
    return ProjectListResponse(
        items=[ProjectResponse.model_validate(project) for project in projects],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def read_project(
    project_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Project:
    try:
        return project_service.get_project(db, current_user.id, project_id)
    except (
        ProjectNotFoundError,
        ProjectPermissionDenied,
        ProjectKeyAlreadyExists,
        ProjectDateRangeInvalid,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)


@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_project_member(
    project_id: int,
    member_data: ProjectMemberCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProjectMemberResponse:
    try:
        membership = project_service.add_project_member(
            db,
            current_user.id,
            project_id,
            member_data,
        )
        return _member_response(membership)
    except (
        ProjectNotFoundError,
        ProjectMemberUserNotFound,
        ProjectMemberAlreadyExists,
        ProjectPermissionDenied,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)


@router.get(
    "/{project_id}/members",
    response_model=list[ProjectMemberResponse],
)
def list_project_members(
    project_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[ProjectMemberResponse]:
    try:
        members = project_service.list_project_members(
            db,
            current_user.id,
            project_id,
        )
        return [_member_response(member) for member in members]
    except (
        ProjectNotFoundError,
        ProjectPermissionDenied,
        ProjectKeyAlreadyExists,
        ProjectDateRangeInvalid,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)


@router.get(
    "/{project_id}/eligible-users",
    response_model=ProjectEligibleUsersResponse,
)
def list_eligible_project_users(
    project_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=150),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ProjectEligibleUsersResponse:
    try:
        users, total = project_service.list_eligible_project_users(
            db,
            current_user.id,
            project_id,
            search,
            page,
            page_size,
        )
    except (
        ProjectNotFoundError,
        ProjectPermissionDenied,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)
    return ProjectEligibleUsersResponse(
        items=[
            ProjectEligibleUserResponse(
                id=user.id,
                name=user.name,
                email=user.email,
            )
            for user in users
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/{project_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_project_member(
    project_id: int,
    user_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        project_service.remove_project_member(
            db,
            current_user.id,
            project_id,
            user_id,
        )
    except (
        ProjectNotFoundError,
        ProjectMemberNotFound,
        ProjectOwnerMembershipConflict,
        ProjectPermissionDenied,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/{project_id}/members/{user_id}/role",
    response_model=ProjectMemberResponse,
)
def update_project_member_role(
    project_id: int,
    user_id: int,
    role_data: ProjectMemberRoleUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProjectMemberResponse:
    try:
        membership = project_service.update_project_member_role(
            db,
            current_user.id,
            project_id,
            user_id,
            role_data,
        )
        return _member_response(membership)
    except (
        ProjectNotFoundError,
        ProjectMemberNotFound,
        ProjectOwnerMembershipConflict,
        ProjectPermissionDenied,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)


@router.get(
    "/{project_id}/workload",
    response_model=ProjectWorkloadResponse,
)
def read_project_workload(
    project_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProjectWorkloadResponse:
    try:
        return get_project_workload(db, current_user.id, project_id)
    except ProjectWorkloadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from exc
    except ProjectWorkloadPermissionDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your project role cannot view team workload",
        ) from exc
    except DashboardServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not load project workload",
        ) from exc


@router.get(
    "/{project_id}/activities",
    response_model=ProjectActivityListResponse,
)
def read_project_activities(
    project_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ProjectActivityListResponse:
    try:
        items, total = list_project_activities(
            db,
            current_user.id,
            project_id,
            page,
            page_size,
        )
    except ProjectActivityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from exc
    except ProjectActivityServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not load project activity",
        ) from exc
    return ProjectActivityListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Project:
    try:
        return project_service.update_project(
            db,
            current_user.id,
            project_id,
            project_data,
        )
    except (
        ProjectNotFoundError,
        ProjectPermissionDenied,
        ProjectKeyAlreadyExists,
        ProjectDateRangeInvalid,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        project_service.delete_project(db, current_user.id, project_id)
    except (
        ProjectNotFoundError,
        ProjectPermissionDenied,
        ProjectServiceError,
    ) as exc:
        _raise_service_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
