from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
APPLICATION_TABLES = {
    "users",
    "projects",
    "project_members",
    "tasks",
    "project_activity",
    "task_comments",
    "notifications",
    "users",
}


def test_initial_migration_upgrades_and_downgrades_clean_database() -> None:
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection

            command.upgrade(config, "head")
            assert APPLICATION_TABLES <= set(inspect(connection).get_table_names())

            command.downgrade(config, "base")
            remaining_tables = set(inspect(connection).get_table_names())
            assert not (APPLICATION_TABLES & remaining_tables)
    finally:
        engine.dispose()


def test_project_role_migration_preserves_members_and_reconciles_owners() -> None:
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection

            command.upgrade(config, "dbf3994e0941")
            connection.execute(
                text(
                    "INSERT INTO users (name, email, hashed_password) VALUES "
                    "('Owner One', 'owner-one@example.com', 'hash'), "
                    "('Owner Two', 'owner-two@example.com', 'hash'), "
                    "('Member', 'member@example.com', 'hash')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO projects (name, owner_id, status) VALUES "
                    "('Project One', 1, 'Active'), "
                    "('Project Two', 2, 'Active')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO project_members (project_id, user_id, role) VALUES "
                    "(1, 3, 'Member'), (2, 1, 'Owner')"
                )
            )
            connection.commit()

            command.upgrade(config, "head")
            memberships = connection.execute(
                text(
                    "SELECT project_id, user_id, role FROM project_members "
                    "ORDER BY project_id, user_id"
                )
            ).all()
            assert memberships == [
                (1, 1, "OWNER"),
                (1, 3, "MEMBER"),
                (2, 1, "MEMBER"),
                (2, 2, "OWNER"),
            ]

            command.downgrade(config, "dbf3994e0941")
            downgraded = connection.execute(
                text("SELECT project_id, user_id, role FROM project_members")
            ).all()
            assert len(downgraded) == 4
            assert {row[2] for row in downgraded} <= {"Owner", "Member"}
    finally:
        engine.dispose()


def test_task_migration_preserves_tasks_and_backfills_new_fields() -> None:
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection

            command.upgrade(config, "dbf3994e0941")
            connection.execute(
                text(
                    "INSERT INTO users (name, email, hashed_password) VALUES "
                    "('Task Owner', 'task-owner@example.com', 'hash')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO projects (name, owner_id, status) VALUES "
                    "('Task Project', 1, 'Active')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO tasks "
                    "(title, project_id, priority, status) VALUES "
                    "('Active legacy task', 1, 'High', 'In Progress'), "
                    "('Completed legacy task', 1, 'Medium', 'Completed')"
                )
            )
            connection.commit()

            command.upgrade(config, "head")
            tasks = connection.execute(
                text(
                    "SELECT title, created_by, priority, status, progress, "
                    "assigned_at, updated_at "
                    "FROM tasks ORDER BY id"
                )
            ).all()
            assert [
                (task[0], task[1], task[2], task[3], task[4])
                for task in tasks
            ] == [
                ("Active legacy task", 1, "HIGH", "IN_PROGRESS", 0),
                ("Completed legacy task", 1, "MEDIUM", "COMPLETED", 100),
            ]
            assert tasks[0][5] is None
            assert tasks[1][5] is None
            assert all(task[6] is not None for task in tasks)

            command.downgrade(config, "7c1f0a2e3b4d")
            remaining_task = connection.execute(
                text("SELECT title, priority, status FROM tasks ORDER BY id LIMIT 1")
            ).one()
            assert remaining_task == ("Active legacy task", "High", "In Progress")
            assert not {
                "created_by",
                "assigned_at",
                "progress",
                "updated_at",
            } & {column["name"] for column in inspect(connection).get_columns("tasks")}
    finally:
        engine.dispose()


def test_project_metadata_migration_preserves_projects_and_backfills_dates() -> None:
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection

            command.upgrade(config, "b87d49e206f1")
            connection.execute(
                text(
                    "INSERT INTO users (name, email, hashed_password) "
                    "VALUES ('Metadata Owner', 'metadata@example.com', 'hash')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO projects (name, owner_id, status, created_at) "
                    "VALUES ('Existing Project', 1, 'Active', '2026-04-15 10:30:00')"
                )
            )
            connection.commit()

            command.upgrade(config, "head")
            project = connection.execute(
                text(
                    "SELECT name, project_key, start_date, priority, category "
                    "FROM projects"
                )
            ).one()
            assert project == (
                "Existing Project",
                None,
                "2026-04-15",
                "MEDIUM",
                None,
            )

            command.downgrade(config, "b87d49e206f1")
            assert connection.execute(
                text("SELECT name FROM projects")
            ).scalar_one() == "Existing Project"
            assert not {
                "project_key",
                "start_date",
                "priority",
                "category",
            } & {column["name"] for column in inspect(connection).get_columns("projects")}
    finally:
        engine.dispose()


def test_discussion_notification_migration_preserves_existing_task_data() -> None:
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection

            command.upgrade(config, "d20a6f1c8942")
            connection.execute(
                text(
                    "INSERT INTO users (name, email, hashed_password) "
                    "VALUES ('Migration Owner', 'migration@example.com', 'hash')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO projects "
                    "(name, owner_id, status, start_date, priority) "
                    "VALUES ('Migration Project', 1, 'Active', '2026-04-15', 'MEDIUM')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO tasks "
                    "(title, project_id, created_by, priority, status) "
                    "VALUES ('Existing work', 1, 1, 'MEDIUM', 'TODO')"
                )
            )
            connection.commit()

            command.upgrade(config, "head")
            connection.execute(
                text(
                    "INSERT INTO task_comments (task_id, user_id, body) "
                    "VALUES (1, 1, 'Existing task discussion')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO notifications "
                    "(recipient_id, actor_user_id, project_id, task_id, kind, title, message) "
                    "VALUES (1, 1, 1, 1, 'task.assigned', 'Task assigned', 'New task')"
                )
            )
            connection.commit()
            assert connection.execute(
                text("SELECT title FROM tasks WHERE id = 1")
            ).scalar_one() == "Existing work"
            assert connection.execute(
                text("SELECT body FROM task_comments WHERE task_id = 1")
            ).scalar_one() == "Existing task discussion"

            command.downgrade(config, "d20a6f1c8942")
            table_names = set(inspect(connection).get_table_names())
            assert "task_comments" not in table_names
            assert "notifications" not in table_names
            assert connection.execute(
                text("SELECT title FROM tasks WHERE id = 1")
            ).scalar_one() == "Existing work"
    finally:
        engine.dispose()


def test_profile_photo_migration_adds_and_removes_photo_column() -> None:
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection

            command.upgrade(config, "f38b2a1c9d74")
            command.upgrade(config, "head")
            assert "profile_photo" in {
                column["name"] for column in inspect(connection).get_columns("users")
            }

            command.downgrade(config, "f38b2a1c9d74")
            assert "profile_photo" not in {
                column["name"] for column in inspect(connection).get_columns("users")
            }
    finally:
        engine.dispose()
