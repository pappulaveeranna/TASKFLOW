from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.database import Base, get_db
from app.main import app
from app.models import User


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    with testing_session() as db:
        db.add(
            User(
                name="Existing User",
                email="existing@example.com",
                hashed_password=hash_password("ExamplePassword123"),
            )
        )
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_register_returns_safe_user_response(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "name": "New User",
            "email": "new@example.com",
            "password": "ExamplePassword123",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert "password" not in response.json()
    assert "hashed_password" not in response.json()


def test_register_rejects_duplicate_email(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Existing User Again",
            "email": "EXISTING@example.com",
            "password": "ExamplePassword123",
        },
    )

    assert response.status_code == 409


def test_login_returns_access_token_and_user(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"email": "EXISTING@example.com", "password": "ExamplePassword123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "existing@example.com"
    assert "hashed_password" not in body["user"]


def test_login_rejects_invalid_credentials_generically(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"email": "existing@example.com", "password": "incorrect"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_requires_and_accepts_access_token(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401

    login_response = client.post(
        "/api/auth/login",
        json={"email": "existing@example.com", "password": "ExamplePassword123"},
    )
    token = login_response.json()["access_token"]
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "existing@example.com"
