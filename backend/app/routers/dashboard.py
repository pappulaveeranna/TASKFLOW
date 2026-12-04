from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies import CurrentUser
from app.schemas import DashboardStatsResponse
from app.services.dashboard_service import (
    DashboardServiceError,
    get_dashboard_stats,
)


router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
def read_dashboard_stats(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> DashboardStatsResponse:
    try:
        return get_dashboard_stats(db, current_user.id)
    except DashboardServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not load dashboard statistics",
        ) from exc
