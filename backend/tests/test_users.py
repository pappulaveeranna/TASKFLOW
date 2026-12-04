import base64
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.database import Base, get_db
from app.main import app
from app.models import Project, ProjectMember, User


@pytest.fixture
def user_client() -> Generator[tuple[TestClient, str], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    with testing_session() as db:
        owner = User(
            name="Project Owner",
            email="owner@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        member = User(
            name="Team Member",
            email="member@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        unrelated_user = User(
            name="Unrelated Person",
            email="unrelated@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        shared_project = Project(name="Shared Project", owner=owner)
        shared_project.memberships.append(
            ProjectMember(user=owner, role="OWNER")
        )
        shared_project.memberships.append(
            ProjectMember(user=member, role="MEMBER")
        )
        unrelated_project = Project(name="Unrelated Project", owner=unrelated_user)
        unrelated_project.memberships.append(
            ProjectMember(user=unrelated_user, role="OWNER")
        )
        db.add_all([shared_project, unrelated_project])
        db.commit()
        owner_token = create_access_token(owner.id)

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, owner_token
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_current_user_profile_read_and_update(user_client) -> None:
    client, token = user_client
    profile = client.get("/api/users/me", headers=_auth(token))

    assert profile.status_code == 200
    assert profile.json()["name"] == "Project Owner"
    assert "hashed_password" not in profile.json()
    assert "password" not in profile.json()

    updated = client.put(
        "/api/users/me",
        headers=_auth(token),
        json={"name": "  Updated Owner  "},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Owner"
    assert updated.json()["email"] == "owner@example.com"


def test_profile_requires_authentication_and_valid_name(user_client) -> None:
    client, token = user_client
    assert client.get("/api/users/me").status_code == 401
    assert client.put(
        "/api/users/me",
        headers=_auth(token),
        json={"name": "   "},
    ).status_code == 422


def test_profile_photo_upload_validates_image_and_persists_it(user_client) -> None:
    client, token = user_client
    photo = "data:image/png;base64," + "iVBORw0KGgo="
    response = client.put(
        "/api/users/me/photo",
        headers=_auth(token),
        json={"photo_data": photo},
    )

    assert response.status_code == 200
    assert response.json()["profile_photo"] == photo
    assert client.get("/api/auth/me", headers=_auth(token)).json()["profile_photo"] == photo

    invalid = client.put(
        "/api/users/me/photo",
        headers=_auth(token),
        json={"photo_data": "data:image/png;base64,ZmFrZQ=="},
    )
    assert invalid.status_code == 422

    max_size_image = b"\xff\xd8\xff" + b"x" * (1_048_576 - 3)
    max_size_photo = "data:image/jpeg;base64," + base64.b64encode(
        max_size_image
    ).decode("ascii")
    accepted = client.put(
        "/api/users/me/photo",
        headers=_auth(token),
        json={"photo_data": max_size_photo},
    )
    assert accepted.status_code == 200

    oversized_image = max_size_image + b"x"
    oversized_photo = "data:image/jpeg;base64," + base64.b64encode(
        oversized_image
    ).decode("ascii")
    oversized = client.put(
        "/api/users/me/photo",
        headers=_auth(token),
        json={"photo_data": oversized_photo},
    )
    assert oversized.status_code == 422


def test_password_change_requires_current_password_and_updates_credentials(user_client) -> None:
    client, token = user_client
    incorrect = client.put(
        "/api/users/me/password",
        headers=_auth(token),
        json={
            "current_password": "incorrect",
            "new_password": "ChangedPassword123",
        },
    )
    assert incorrect.status_code == 400

    updated = client.put(
        "/api/users/me/password",
        headers=_auth(token),
        json={
            "current_password": "ExamplePassword123",
            "new_password": "ChangedPassword123",
        },
    )
    assert updated.status_code == 204
    assert client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "ChangedPassword123"},
    ).status_code == 200
    assert client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "ExamplePassword123"},
    ).status_code == 401


def test_user_search_only_returns_shared_project_members(user_client) -> None:
    client, token = user_client

    all_eligible = client.get("/api/users", headers=_auth(token))
    assert all_eligible.status_code == 200
    assert {user["email"] for user in all_eligible.json()} == {
        "owner@example.com",
        "member@example.com",
    }

    by_name = client.get(
        "/api/users?search=team",
        headers=_auth(token),
    )
    assert [user["email"] for user in by_name.json()] == ["member@example.com"]

    by_email = client.get(
        "/api/users?search=OWNER@EXAMPLE",
        headers=_auth(token),
    )
    assert [user["email"] for user in by_email.json()] == ["owner@example.com"]
