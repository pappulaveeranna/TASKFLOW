from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.database import Base, get_db
from app.main import app
from app.models import User


@pytest.fixture
def task_client() -> Generator[tuple[TestClient, str, str, str], None, None]:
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
            name="Project Member",
            email="member@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        outsider = User(
            name="Outsider",
            email="outsider@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        db.add_all([owner, member, outsider])
        db.commit()
        owner_token = create_access_token(owner.id)
        member_token = create_access_token(member.id)
        outsider_token = create_access_token(outsider.id)

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, owner_token, member_token, outsider_token
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_project(client: TestClient, owner_token: str) -> int:
    response = client.post(
        "/api/projects",
        headers=_auth(owner_token),
        json={"name": "Task API Project"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_task_crud_and_member_assignment(task_client) -> None:
    client, owner_token, member_token, _ = task_client
    project_id = _make_project(client, owner_token)
    membership = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "member@example.com"},
    )
    assert membership.status_code == 201
    member_id = membership.json()["user_id"]

    created = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={
            "title": "Build API",
            "description": "Implement task routes",
            "project_id": project_id,
            "assigned_to": member_id,
            "priority": "HIGH",
            "due_date": "2027-01-20",
        },
    )
    assert created.status_code == 201
    task = created.json()
    assert task["assigned_to"] == member_id
    assert task["assigned_to_name"] == "Project Member"
    assert task["assigned_to_email"] == "member@example.com"
    assert task["status"] == "TODO"
    assert task["created_by"] == 1
    assert task["progress"] == 0
    assert task["updated_at"]
    owner_task = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={
            "title": "Owner-only task",
            "project_id": project_id,
            "assigned_to": 1,
        },
    )
    assert owner_task.status_code == 201
    mine = client.get("/api/tasks/mine", headers=_auth(member_token))
    assert mine.status_code == 200
    assert mine.json()["total"] == 1
    assert mine.json()["items"][0]["id"] == task["id"]
    assert mine.json()["items"][0]["project_name"] == "Task API Project"
    assert client.get(
        "/api/tasks/mine?status=COMPLETED",
        headers=_auth(member_token),
    ).json()["total"] == 0

    member_read = client.get(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
    )
    assert member_read.status_code == 200

    assert client.post(
        "/api/tasks",
        headers=_auth(member_token),
        json={"title": "Member-created task", "project_id": project_id},
    ).status_code == 403
    assert client.put(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
        json={"title": "Member cannot edit task details"},
    ).status_code == 403

    updated = client.put(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
        json={"status": "IN_PROGRESS", "progress": 45},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Build API"
    assert updated.json()["status"] == "IN_PROGRESS"
    assert updated.json()["progress"] == 45
    assert client.put(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
        json={"progress": 101},
    ).status_code == 422
    completed = client.put(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
        json={"status": "COMPLETED"},
    )
    assert completed.status_code == 200
    assert completed.json()["progress"] == 100
    reopened = client.put(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
        json={"status": "IN_PROGRESS"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["progress"] == 0

    assert client.delete(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
    ).status_code == 403
    deleted = client.delete(
        f"/api/tasks/{task['id']}",
        headers=_auth(owner_token),
    )
    assert deleted.status_code == 204
    assert client.get(
        f"/api/tasks/{task['id']}",
        headers=_auth(owner_token),
    ).status_code == 404


def test_task_filters_sorting_and_pagination(task_client) -> None:
    client, owner_token, member_token, _ = task_client
    project_id = _make_project(client, owner_token)
    member_id = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "member@example.com"},
    ).json()["user_id"]
    tasks = [
        {
            "title": "Write API tests",
            "project_id": project_id,
            "assigned_to": member_id,
            "status": "IN_PROGRESS",
            "priority": "HIGH",
            "due_date": "2027-01-10",
        },
        {
            "title": "Write project docs",
            "project_id": project_id,
            "assigned_to": member_id,
            "status": "TODO",
            "priority": "MEDIUM",
            "due_date": "2027-02-10",
        },
        {
            "title": "Review API tests",
            "project_id": project_id,
            "status": "IN_PROGRESS",
            "priority": "HIGH",
            "due_date": "2027-01-15",
        },
    ]
    for task in tasks:
        assert client.post("/api/tasks", headers=_auth(owner_token), json=task).status_code == 201

    response = client.get(
        f"/api/tasks?search=api&project_id={project_id}&status=IN_PROGRESS"
        "&priority=HIGH&due_after=2027-01-01&due_before=2027-01-31"
        "&sort_by=due_date&sort_order=asc&page=1&page_size=1",
        headers=_auth(member_token),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 1
    assert body["items"][0]["title"] == "Write API tests"

    status_filter = client.get(
        f"/api/tasks?project_id={project_id}&status=TODO",
        headers=_auth(owner_token),
    )
    assert status_filter.status_code == 200
    assert [task["title"] for task in status_filter.json()["items"]] == [
        "Write project docs"
    ]

    priority_filter = client.get(
        f"/api/tasks?project_id={project_id}&priority=MEDIUM",
        headers=_auth(owner_token),
    )
    assert priority_filter.status_code == 200
    assert [task["title"] for task in priority_filter.json()["items"]] == [
        "Write project docs"
    ]

    assigned_tasks = client.get(
        f"/api/tasks?assigned_to={member_id}",
        headers=_auth(member_token),
    )
    assert assigned_tasks.status_code == 200
    assert assigned_tasks.json()["total"] == 2


def test_task_membership_authorization_and_assignee_validation(task_client) -> None:
    client, owner_token, _, outsider_token = task_client
    project_id = _make_project(client, owner_token)
    invalid_assignee = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={
            "title": "Invalid assignment",
            "project_id": project_id,
            "assigned_to": 3,
        },
    )
    assert invalid_assignee.status_code == 422

    created = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={"title": "Owner task", "project_id": project_id},
    )
    task_id = created.json()["id"]
    assert client.put(
        f"/api/tasks/{task_id}",
        headers=_auth(owner_token),
        json={"assigned_to": 3},
    ).status_code == 422
    assert client.get(
        f"/api/tasks/{task_id}",
        headers=_auth(outsider_token),
    ).status_code == 404
    assert client.get("/api/tasks", headers=_auth(outsider_token)).json()["total"] == 0
    assert client.put(
        f"/api/tasks/{task_id}",
        headers=_auth(outsider_token),
        json={"title": "Unauthorized edit"},
    ).status_code == 404
    assert client.delete(
        f"/api/tasks/{task_id}",
        headers=_auth(outsider_token),
    ).status_code == 404


def test_user_cannot_create_task_for_another_users_project(task_client) -> None:
    client, owner_token, _, outsider_token = task_client
    project_id = _make_project(client, owner_token)

    response = client.post(
        "/api/tasks",
        headers=_auth(outsider_token),
        json={"title": "Unauthorized task", "project_id": project_id},
    )

    assert response.status_code == 404


def test_owner_can_be_assigned_to_owned_project_task(task_client) -> None:
    client, owner_token, _, _ = task_client
    project_id = _make_project(client, owner_token)
    owner_id = client.get("/api/auth/me", headers=_auth(owner_token)).json()["id"]

    response = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={
            "title": "Owner assigned task",
            "project_id": project_id,
            "assigned_to": owner_id,
        },
    )

    assert response.status_code == 201
    assert response.json()["assigned_to"] == owner_id


def test_task_notifications_discussion_and_recipient_isolation(task_client) -> None:
    client, owner_token, member_token, outsider_token = task_client
    project_id = _make_project(client, owner_token)
    membership = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "member@example.com"},
    )
    member_id = membership.json()["user_id"]
    task = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={
            "title": "Prepare the release",
            "description": "Review the release checklist and prepare the final notes.",
            "project_id": project_id,
            "assigned_to": member_id,
            "priority": "HIGH",
            "due_date": "2026-12-10",
        },
    ).json()

    assigned_notifications = client.get(
        "/api/notifications",
        headers=_auth(member_token),
    )
    assert assigned_notifications.status_code == 200
    assert assigned_notifications.json()["unread_count"] == 1
    assignment = assigned_notifications.json()["items"][0]
    assert assignment["kind"] == "task.assigned"
    assert assignment["task_id"] == task["id"]
    assert assignment["email_status"] == "not_configured"
    assert "Priority: High" in assignment["message"]
    assert "Status: Todo" in assignment["message"]
    assert "Due: 2026-12-10" in assignment["message"]
    assert "Review the release checklist and prepare the final notes." in assignment["message"]
    assert client.get(
        f"/api/tasks/{task['id']}/comments",
        headers=_auth(outsider_token),
    ).status_code == 404
    lead_membership = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "outsider@example.com"},
    )
    assert lead_membership.status_code == 201
    lead_id = lead_membership.json()["id"]
    assert client.patch(
        f"/api/projects/{project_id}/members/{lead_id}/role",
        headers=_auth(owner_token),
        json={"role": "TEAM_LEAD"},
    ).status_code == 200

    question = client.post(
        f"/api/tasks/{task['id']}/comments",
        headers=_auth(member_token),
        json={"body": "Which release notes should I use?"},
    )
    assert question.status_code == 201
    assert question.json()["author_name"] == "Project Member"
    assert client.get(
        "/api/notifications",
        headers=_auth(owner_token),
    ).json()["items"][0]["kind"] == "task.comment"

    reply = client.post(
        f"/api/tasks/{task['id']}/comments",
        headers=_auth(owner_token),
        json={
            "body": "Use the draft in the shared folder.",
            "parent_comment_id": question.json()["id"],
        },
    )
    assert reply.status_code == 201
    assert reply.json()["parent_comment_id"] == question.json()["id"]
    assert client.get(
        f"/api/tasks/{task['id']}/comments",
        headers=_auth(member_token),
    ).json()["items"] == [
        question.json(),
        reply.json(),
    ]

    progress = client.put(
        f"/api/tasks/{task['id']}",
        headers=_auth(member_token),
        json={"status": "IN_PROGRESS", "progress": 40},
    )
    assert progress.status_code == 200
    owner_notifications = client.get(
        "/api/notifications",
        headers=_auth(owner_token),
    ).json()["items"]
    assert any(notification["kind"] == "task.progress" for notification in owner_notifications)
    lead_notifications = client.get(
        "/api/notifications",
        headers=_auth(outsider_token),
    ).json()["items"]
    assert any(notification["kind"] == "task.progress" for notification in lead_notifications)

    member_inbox = client.get(
        "/api/notifications",
        headers=_auth(member_token),
    ).json()
    assert member_inbox["unread_count"] == 2
    assert client.patch(
        f"/api/notifications/{assignment['id']}/read",
        headers=_auth(owner_token),
    ).status_code == 404
    assert client.patch(
        f"/api/notifications/{assignment['id']}/read",
        headers=_auth(member_token),
    ).status_code == 200
    marked_all = client.patch(
        "/api/notifications/read-all",
        headers=_auth(member_token),
    )
    assert marked_all.status_code == 200
    assert marked_all.json()["updated_count"] == 1
    assert client.get(
        "/api/notifications",
        headers=_auth(member_token),
    ).json()["unread_count"] == 0
    assert client.delete(
        f"/api/projects/{project_id}/members/{member_id}",
        headers=_auth(owner_token),
    ).status_code == 204
    assert client.get(
        "/api/notifications",
        headers=_auth(member_token),
    ).json()["total"] == 0


def test_task_comment_replies_must_belong_to_same_task(task_client) -> None:
    client, owner_token, member_token, _ = task_client
    project_id = _make_project(client, owner_token)
    membership = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "member@example.com"},
    )
    assert membership.status_code == 201
    question_task = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={"title": "Question task", "project_id": project_id},
    ).json()
    other_task = client.post(
        "/api/tasks",
        headers=_auth(owner_token),
        json={"title": "Other task", "project_id": project_id},
    ).json()
    question = client.post(
        f"/api/tasks/{question_task['id']}/comments",
        headers=_auth(member_token),
        json={"body": "Can I start this?"},
    )
    assert question.status_code == 201

    invalid_reply = client.post(
        f"/api/tasks/{other_task['id']}/comments",
        headers=_auth(owner_token),
        json={
            "body": "This reply belongs elsewhere.",
            "parent_comment_id": question.json()["id"],
        },
    )
    assert invalid_reply.status_code == 422
