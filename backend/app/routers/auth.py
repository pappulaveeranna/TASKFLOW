from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.db.database import get_db
from app.dependencies import CurrentUser
from app.models import User
from app.schemas import AuthTokenResponse, UserCreate, UserLogin, UserResponse


router = APIRouter(prefix="/api/auth", tags=["authentication"])


def _database_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="A database error occurred",
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    user_data: UserCreate,
    db: Session = Depends(get_db),
) -> User:
    try:
        existing_user = db.scalar(select(User).where(User.email == user_data.email))
    except SQLAlchemyError as exc:
        db.rollback()
        raise _database_error() from exc
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        try:
            duplicate = db.scalar(select(User.id).where(User.email == user_data.email))
        except SQLAlchemyError as query_exc:
            db.rollback()
            raise _database_error() from query_exc
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            ) from exc
        raise _database_error() from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise _database_error() from exc
    return user


@router.post("/login", response_model=AuthTokenResponse)
def login(
    credentials: UserLogin,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    try:
        user = db.scalar(select(User).where(User.email == credentials.email))
    except SQLAlchemyError as exc:
        db.rollback()
        raise _database_error() from exc

    if user is None or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthTokenResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def read_current_user(user: CurrentUser) -> User:
    return user
