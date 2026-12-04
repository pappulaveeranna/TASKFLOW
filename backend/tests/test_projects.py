from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.database import Base, get_db
from app.main import app
from app.models import Task, User


@pytest.fixture
def project_client() -> Generator[
    tuple[TestClient, str, str, str, sessionmaker],
    None,
    None,
]:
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
        user_a = User(
            name="User A",
            email="user-a@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        user_b = User(
            name="User B",
            email="user-b@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        user_c = User(
            name="User C",
            email="user-c@example.com",
            hashed_password=hash_password("ExamplePassword123"),
        )
        db.add_all([user_a, user_b, user_c])
        db.commit()
        token_a = create_access_token(user_a.id)
        token_b = create_access_token(user_b.id)
        token_c = create_access_token(user_c.id)

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, token_a, token_b, token_c, testing_session
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_project_crud_and_filters(project_client) -> None:
    client, token_a, _, _, _ = project_client
    created = client.post(
        "/api/projects",
        headers=_auth(token_a),
        json={
            "name": "Website Redesign",
            "description": "Refresh the public site",
            "deadline": "2027-01-15",
            "start_date": "2026-12-01",
            "project_key": "web-redesign",
            "priority": "HIGH",
            "category": "Web",
        },
    )
    assert created.status_code == 201
    project = created.json()
    assert project["owner_id"] == 1
    assert project["owner_name"] == "User A"
    assert project["status"] == "Active"
    assert project["project_key"] == "WEB-REDESIGN"
    assert project["start_date"] == "2026-12-01"
    assert project["priority"] == "HIGH"
    assert project["category"] == "Web"

    duplicate_key = client.post(
        "/api/projects",
        headers=_auth(token_a),
        json={"name": "Duplicate Key Project", "project_key": "web-redesign"},
    )
    assert duplicate_key.status_code == 409
    invalid_range = client.post(
        "/api/projects",
        headers=_auth(token_a),
        json={
            "name": "Invalid Dates",
            "start_date": "2026-12-10",
            "deadline": "2026-12-09",
        },
    )
    assert invalid_range.status_code == 422

    second = client.post(
        "/api/projects",
        headers=_auth(token_a),
        json={"name": "Mobile App", "status": "On Hold"},
    )
    assert second.status_code == 201

    listing = client.get(
        "/api/projects?search=website&status=Active&page=1&page_size=1",
        headers=_auth(token_a),
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["id"] == project["id"]

    details = client.get(f"/api/projects/{project['id']}", headers=_auth(token_a))
    assert details.status_code == 200
    assert details.json()["description"] == "Refresh the public site"

    updated = client.put(
        f"/api/projects/{project['id']}",
        headers=_auth(token_a),
        json={"status": "Completed"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Website Redesign"
    assert updated.json()["status"] == "Completed"
    assert updated.json()["project_key"] == "WEB-REDESIGN"
    invalid_update = client.put(
        f"/api/projects/{project['id']}",
        headers=_auth(token_a),
        json={"start_date": "2027-01-20"},
    )
    assert invalid_update.status_code == 422

    deleted = client.delete(f"/api/projects/{project['id']}", headers=_auth(token_a))
    assert deleted.status_code == 204
    assert client.get(
        f"/api/projects/{project['id']}",
        headers=_auth(token_a),
    ).status_code == 404


def test_user_cannot_access_or_modify_another_users_project(project_client) -> None:
    client, token_a, token_b, token_c, _ = project_client
    created = client.post(
        "/api/projects",
        headers=_auth(token_a),
        json={"name": "Private Project"},
    )
    project_id = created.json()["id"]
    member_added = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(token_a),
        json={"email": "user-b@example.com"},
    )
    assert member_added.status_code == 201
    assert member_added.json()["role"] == "MEMBER"

    assert client.get("/api/projects", headers=_auth(token_b)).json()["total"] == 1
    assert client.get(
        f"/api/projects/{project_id}",
        headers=_auth(token_b),
    ).status_code == 200
    assert client.get("/api/projects", headers=_auth(token_c)).json()["total"] == 0
    assert client.get(
        f"/api/projects/{project_id}",
        headers=_auth(token_c),
    ).status_code == 404
    assert client.put(
        f"/api/projects/{project_id}",
        headers=_auth(token_c),
        json={"name": "Hijacked Project"},
    ).status_code == 404
    assert client.delete(
        f"/api/projects/{project_id}",
        headers=_auth(token_c),
    ).status_code == 404
    assert client.put(
        f"/api/projects/{project_id}",
        headers=_auth(token_b),
        json={"name": "Member cannot edit project"},
    ).status_code == 403

    owner_view = client.get(
        f"/api/projects/{project_id}",
        headers=_auth(token_a),
    )
    assert owner_view.status_code == 200
    assert owner_view.json()["name"] == "Private Project"


def test_deleting_project_cascades_to_tasks(project_client) -> None:
    client, token_a, _, _, testing_session = project_client
    project_response = client.post(
        "/api/projects",
        headers=_auth(token_a),
        json={"name": "Project with task"},
    )
    project_id = project_response.json()["id"]
    with testing_session() as db:
        db.add(Task(project_id=project_id, title="Task to remove", created_by=1))
        db.commit()

    response = client.delete(f"/api/projects/{project_id}", headers=_auth(token_a))
    assert response.status_code == 204
    with testing_session() as db:
        assert db.scalar(select(Task).where(Task.project_id == project_id)) is None


def test_project_member_management_and_eligible_search(project_client) -> None:
    client, owner_token, member_token, outsider_token, _ = project_client
    project_id = client.post(
        "/api/projects",
        headers=_auth(owner_token),
        json={"name": "Team Project"},
    ).json()["id"]

    listed = client.get(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
    )
    assert listed.status_code == 200
    assert listed.json()[0]["role"] == "OWNER"
    assert listed.json()[0]["name"] == "User A"
    assert listed.json()[0]["email"] == "user-a@example.com"

    eligible = client.get(
        f"/api/projects/{project_id}/eligible-users?search=user-c&page=1&page_size=1",
        headers=_auth(owner_token),
    )
    assert eligible.status_code == 200
    assert eligible.json()["total"] == 1
    assert eligible.json()["items"] == [
        {"id": 3, "name": "User C", "email": "user-c@example.com"}
    ]
    assert "hashed_password" not in eligible.text

    added = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "user-b@example.com"},
    )
    assert added.status_code == 201
    assert added.json()["role"] == "MEMBER"
    assert added.json()["name"] == "User B"
    assert client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "user-b@example.com"},
    ).status_code == 409

    assert client.get(
        f"/api/projects/{project_id}/eligible-users",
        headers=_auth(member_token),
    ).status_code == 403
    assert client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(member_token),
        json={"email": "user-c@example.com"},
    ).status_code == 403
    assert client.delete(
        f"/api/projects/{project_id}/members/1",
        headers=_auth(owner_token),
    ).status_code == 409

    removed = client.delete(
        f"/api/projects/{project_id}/members/2",
        headers=_auth(owner_token),
    )
    assert removed.status_code == 204
    assert client.get(
        f"/api/projects/{project_id}",
        headers=_auth(member_token),
    ).status_code == 404
    assert client.get(
        f"/api/projects/{project_id}/eligible-users?search=user-b",
        headers=_auth(owner_token),
    ).json()["total"] == 1
    assert client.delete(
        f"/api/projects/{project_id}/members/2",
        headers=_auth(owner_token),
    ).status_code == 404


def test_owner_assigns_single_team_lead_and_removed_member_loses_access(
    project_client,
) -> None:
    client, owner_token, member_token, outsider_token, _ = project_client
    project_id = client.post(
        "/api/projects",
        headers=_auth(owner_token),
        json={"name": "Lead Project"},
    ).json()["id"]
    member_ids = []
    for email in ("user-b@example.com", "user-c@example.com"):
        response = client.post(
            f"/api/projects/{project_id}/members",
            headers=_auth(owner_token),
            json={"email": email},
        )
        assert response.status_code == 201
        member_ids.append(response.json()["user_id"])

    lead_response = client.patch(
        f"/api/projects/{project_id}/members/{member_ids[0]}/role",
        headers=_auth(owner_token),
        json={"role": "TEAM_LEAD"},
    )
    assert lead_response.status_code == 200
    assert lead_response.json()["role"] == "TEAM_LEAD"
    assert client.post(
        "/api/tasks",
        headers=_auth(member_token),
        json={"title": "Lead task", "project_id": project_id},
    ).status_code == 201

    replacement = client.patch(
        f"/api/projects/{project_id}/members/{member_ids[1]}/role",
        headers=_auth(owner_token),
        json={"role": "TEAM_LEAD"},
    )
    assert replacement.status_code == 200
    members = client.get(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
    ).json()
    assert [member["user_id"] for member in members if member["role"] == "TEAM_LEAD"] == [
        member_ids[1]
    ]
    assert client.patch(
        f"/api/projects/{project_id}/members/{member_ids[0]}/role",
        headers=_auth(member_token),
        json={"role": "TEAM_LEAD"},
    ).status_code == 403
    assert client.patch(
        f"/api/projects/{project_id}/members/{member_ids[0]}/role",
        headers=_auth(owner_token),
        json={"role": "OWNER"},
    ).status_code == 422
    assert client.patch(
        f"/api/projects/{project_id}/members/99999/role",
        headers=_auth(owner_token),
        json={"role": "MEMBER"},
    ).status_code == 404

    assert client.delete(
        f"/api/projects/{project_id}/members/{member_ids[1]}",
        headers=_auth(owner_token),
    ).status_code == 204
    assert client.get(
        f"/api/projects/{project_id}",
        headers=_auth(outsider_token),
    ).status_code == 404


def test_project_workload_aggregates_tasks_and_enforces_roles(project_client) -> None:
    client, owner_token, member_token, outsider_token, _ = project_client
    project_id = client.post(
        "/api/projects",
        headers=_auth(owner_token),
        json={"name": "Workload Project"},
    ).json()["id"]
    member = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "user-b@example.com"},
    ).json()
    lead = client.patch(
        f"/api/projects/{project_id}/members/{member['user_id']}/role",
        headers=_auth(owner_token),
        json={"role": "TEAM_LEAD"},
    )
    assert lead.status_code == 200
    for task in (
        {
            "title": "Open task",
            "assigned_to": 1,
            "status": "TODO",
            "due_date": "2026-01-01",
        },
        {
            "title": "Completed task",
            "assigned_to": 1,
            "status": "COMPLETED",
        },
        {
            "title": "Lead task",
            "assigned_to": member["user_id"],
            "status": "IN_PROGRESS",
        },
    ):
        response = client.post(
            "/api/tasks",
            headers=_auth(member_token),
            json={"project_id": project_id, **task},
        )
        assert response.status_code == 201

    workload = client.get(
        f"/api/projects/{project_id}/workload",
        headers=_auth(owner_token),
    )
    assert workload.status_code == 200
    assert workload.json()["project_name"] == "Workload Project"
    by_user = {member["user_id"]: member for member in workload.json()["members"]}
    assert by_user[1] == {
        "user_id": 1,
        "name": "User A",
        "email": "user-a@example.com",
        "role": "OWNER",
        "total_assigned_tasks": 2,
        "todo_tasks": 1,
        "in_progress_tasks": 0,
        "completed_tasks": 1,
        "overdue_tasks": 1,
        "completion_percentage": 50,
    }
    assert by_user[2]["role"] == "TEAM_LEAD"
    assert by_user[2]["in_progress_tasks"] == 1
    assert client.get(
        f"/api/projects/{project_id}/workload",
        headers=_auth(member_token),
    ).status_code == 200
    assert client.get(
        f"/api/projects/{project_id}/workload",
        headers=_auth(outsider_token),
    ).status_code == 404

    demoted = client.patch(
        f"/api/projects/{project_id}/members/{member['user_id']}/role",
        headers=_auth(owner_token),
        json={"role": "MEMBER"},
    )
    assert demoted.status_code == 200
    assert client.get(
        f"/api/projects/{project_id}/workload",
        headers=_auth(member_token),
    ).status_code == 403


def test_owner_lead_member_task_workflow(project_client) -> None:
    client, owner_token, lead_token, member_token, _ = project_client
    project_id = client.post(
        "/api/projects",
        headers=_auth(owner_token),
        json={"name": "Workflow Acceptance"},
    ).json()["id"]
    lead = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "user-b@example.com"},
    ).json()
    member = client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(owner_token),
        json={"email": "user-c@example.com"},
    ).json()
    assert client.patch(
        f"/api/projects/{project_id}/members/{lead['user_id']}/role",
        headers=_auth(owner_token),
        json={"role": "TEAM_LEAD"},
    ).status_code == 200

    assigned = client.post(
        "/api/tasks",
        headers=_auth(lead_token),
        json={
            "title": "Member-owned task",
            "project_id": project_id,
            "assigned_to": member["user_id"],
        },
    )
    assert assigned.status_code == 201
    task_id = assigned.json()["id"]
    assert assigned.json()["created_by"] == lead["user_id"]
    assert assigned.json()["created_by_name"] == "User B"
    my_tasks = client.get("/api/tasks/mine", headers=_auth(member_token))
    assert [task["id"] for task in my_tasks.json()["items"]] == [task_id]

    assert client.put(
        f"/api/tasks/{task_id}",
        headers=_auth(member_token),
        json={"status": "IN_PROGRESS"},
    ).status_code == 200
    for token in (owner_token, lead_token):
        task = client.get(f"/api/tasks/{task_id}", headers=_auth(token))
        assert task.status_code == 200
        assert task.json()["status"] == "IN_PROGRESS"

    assert client.post(
        f"/api/projects/{project_id}/members",
        headers=_auth(member_token),
        json={"email": "owner@example.com"},
    ).status_code == 403
    assert client.post(
        "/api/tasks",
        headers=_auth(member_token),
        json={"title": "Unauthorized task", "project_id": project_id},
    ).status_code == 403
    assert client.delete(
        f"/api/projects/{project_id}",
        headers=_auth(member_token),
    ).status_code == 403
    assert client.delete(
        f"/api/projects/{project_id}",
        headers=_auth(lead_token),
    ).status_code == 403
    assert client.put(
        f"/api/tasks/{task_id}",
        headers=_auth(member_token),
        json={"assigned_to": lead["user_id"]},
    ).status_code == 403
    assert client.delete(
        f"/api/tasks/{task_id}",
        headers=_auth(member_token),
    ).status_code == 403

    workload = client.get(
        f"/api/projects/{project_id}/workload",
        headers=_auth(owner_token),
    )
    assert workload.status_code == 200
    row = next(item for item in workload.json()["members"] if item["user_id"] == member["user_id"])
    assert row["in_progress_tasks"] == 1
    assert row["total_assigned_tasks"] == 1

    activity = client.get(
        f"/api/projects/{project_id}/activities?page=1&page_size=100",
        headers=_auth(member_token),
    )
    assert activity.status_code == 200
    actions = [item["action"] for item in activity.json()["items"]]
    assert "project.created" in actions
    assert "member.added" in actions
    assert "team_lead.assigned" in actions
    assert "task.created" in actions
    assert "task.assigned" in actions
    assert "task.status_changed" in actions

    assert client.delete(
        f"/api/tasks/{task_id}",
        headers=_auth(lead_token),
    ).status_code == 204
    history_after_delete = client.get(
        f"/api/projects/{project_id}/activities?page=1&page_size=100",
        headers=_auth(owner_token),
    ).json()["items"]
    deleted_event = next(item for item in history_after_delete if item["action"] == "task.deleted")
    assert deleted_event["task_id"] is None
