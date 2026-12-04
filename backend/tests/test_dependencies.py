from collections.abc import Generator
from datetime import timedelta

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.database import Base, get_db
from app.dependencies import get_current_user
from app.models import User


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        db.add(
            User(
                name="Test User",
                email="test@example.com",
                hashed_password=hash_password("ExamplePassword123"),
            )
        )
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with TestingSessionLocal() as db:
            yield db

    app = FastAPI()
    app.dependency_overrides[get_db] = override_get_db

    @app.get("/me")
    def read_me(user: User = Depends(get_current_user)) -> dict[str, int]:
        return {"id": user.id}

    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_current_user_accepts_valid_token(client: TestClient) -> None:
    token = create_access_token(1)
    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json() == {"id": 1}


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        create_access_token(1, timedelta(seconds=-1)),
        create_access_token(999),
    ],
)
def test_current_user_rejects_invalid_expired_or_unknown_user_token(
    client: TestClient,
    token: str,
) -> None:
    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_current_user_requires_bearer_token(client: TestClient) -> None:
    response = client.get("/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
