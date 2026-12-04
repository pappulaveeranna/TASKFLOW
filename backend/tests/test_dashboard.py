from collections.abc import Generator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.database import Base, get_db
from app.main import app
from app.models import Project, ProjectMember, Task, User


@pytest.fixture
def dashboard_client() -> Generator[tuple[TestClient, str, str], None, None]:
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
    today = date.today()
    with testing_session() as db:
        owner = User(
            name="Dashboard Owner",
            email="dashboard-owner@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        member = User(
            name="Dashboard Member",
            email="dashboard-member@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        outside_user = User(
            name="Outside User",
            email="outside@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        empty_user = User(
            name="Empty User",
            email="empty@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        db.add(empty_user)

        owned_project = Project(name="Alpha", owner=owner, status="Active")
        owned_project.memberships.append(ProjectMember(user=owner, role="OWNER"))
        shared_project = Project(name="Shared", owner=member, status="On Hold")
        shared_project.memberships.extend(
            [
                ProjectMember(user=member, role="OWNER"),
                ProjectMember(user=owner, role="MEMBER"),
            ]
        )
        empty_project = Project(name="Empty", owner=owner, status="Active")
        empty_project.memberships.append(ProjectMember(user=owner, role="OWNER"))
        outside_project = Project(name="Outside", owner=outside_user, status="Active")
        outside_project.memberships.append(
            ProjectMember(user=outside_user, role="OWNER")
        )
        db.add_all(
            [
                owned_project,
                shared_project,
                empty_project,
                outside_project,
            ]
        )
        db.flush()
        db.add_all(
            [
                Task(
                    title="Past todo",
                    project=owned_project,
                    created_by=owner.id,
                    assigned_to=owner.id,
                    status="TODO",
                    priority="LOW",
                    due_date=today - timedelta(days=1),
                ),
                Task(
                    title="Past in progress",
                    project=owned_project,
                    created_by=owner.id,
                    status="IN_PROGRESS",
                    priority="MEDIUM",
                    due_date=today - timedelta(days=1),
                ),
                Task(
                    title="Past completed",
                    project=owned_project,
                    created_by=owner.id,
                    status="COMPLETED",
                    priority="HIGH",
                    due_date=today - timedelta(days=1),
                ),
                Task(
                    title="Future todo",
                    project=owned_project,
                    created_by=owner.id,
                    assigned_to=owner.id,
                    status="TODO",
                    priority="HIGH",
                    due_date=today + timedelta(days=1),
                ),
                Task(
                    title="Shared completed",
                    project=shared_project,
                    created_by=member.id,
                    status="COMPLETED",
                    priority="MEDIUM",
                    due_date=today + timedelta(days=1),
                ),
                Task(
                    title="Outside task",
                    project=outside_project,
                    created_by=outside_user.id,
                    status="COMPLETED",
                    priority="LOW",
                    due_date=today - timedelta(days=1),
                ),
            ]
        )
        db.commit()
        owner_token = create_access_token(owner.id)
        empty_token = create_access_token(empty_user.id)

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, owner_token, empty_token
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_dashboard_aggregates_only_accessible_data(dashboard_client) -> None:
    client, owner_token, _ = dashboard_client
    response = client.get("/api/dashboard/stats", headers=_auth(owner_token))

    assert response.status_code == 200
    stats = response.json()
    assert stats["total_accessible_projects"] == 3
    assert stats["owned_projects"] == 2
    assert stats["member_projects"] == 1
    assert stats["my_assigned_tasks"] == 2
    assert stats["active_projects"] == 2
    assert stats["total_accessible_tasks"] == 5
    assert stats["todo_tasks"] == 2
    assert stats["in_progress_tasks"] == 1
    assert stats["completed_tasks"] == 2
    assert stats["overdue_tasks"] == 2
    assert stats["completion_percentage"] == 40
    assert stats["tasks_by_priority"] == {"LOW": 1, "MEDIUM": 2, "HIGH": 2}
    assert stats["tasks_by_status"] == {
        "TODO": 2,
        "IN_PROGRESS": 1,
        "COMPLETED": 2,
    }
    assert [
        (
            project["name"],
            project["total_tasks"],
            project["completed_tasks"],
            project["completion_percentage"],
        )
        for project in stats["project_progress"]
    ] == [
        ("Alpha", 4, 1, 25),
        ("Empty", 0, 0, 0),
        ("Shared", 1, 1, 100),
    ]


def test_dashboard_handles_no_projects_and_requires_auth(dashboard_client) -> None:
    client, _, empty_token = dashboard_client
    assert client.get("/api/dashboard/stats").status_code == 401

    response = client.get(
        "/api/dashboard/stats",
        headers=_auth(empty_token),
    )
    assert response.status_code == 200
    assert response.json() == {
        "total_accessible_projects": 0,
        "owned_projects": 0,
        "member_projects": 0,
        "my_assigned_tasks": 0,
        "active_projects": 0,
        "total_accessible_tasks": 0,
        "todo_tasks": 0,
        "in_progress_tasks": 0,
        "completed_tasks": 0,
        "overdue_tasks": 0,
        "completion_percentage": 0,
        "tasks_by_priority": {"LOW": 0, "MEDIUM": 0, "HIGH": 0},
        "tasks_by_status": {"TODO": 0, "IN_PROGRESS": 0, "COMPLETED": 0},
        "project_progress": [],
    }
