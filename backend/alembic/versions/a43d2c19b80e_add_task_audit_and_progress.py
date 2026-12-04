"""Add task authorship, progress, and canonical task values.

Revision ID: a43d2c19b80e
Revises: 7c1f0a2e3b4d
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a43d2c19b80e"
down_revision: Union[str, Sequence[str], None] = "7c1f0a2e3b4d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_constraint("ck_tasks_priority", type_="check")
        batch_op.drop_constraint("ck_tasks_status", type_="check")
        batch_op.add_column(sa.Column("created_by", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("assigned_at", sa.DateTime(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "progress",
                sa.Integer(),
                server_default=sa.text("0"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            "fk_tasks_created_by_users",
            "users",
            ["created_by"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index("ix_tasks_created_by", ["created_by"], unique=False)

    op.execute(
        "UPDATE tasks SET created_by = "
        "(SELECT projects.owner_id FROM projects WHERE projects.id = tasks.project_id) "
        "WHERE created_by IS NULL"
    )
    op.execute(
        "UPDATE tasks SET priority = CASE priority "
        "WHEN 'Low' THEN 'LOW' WHEN 'Medium' THEN 'MEDIUM' "
        "WHEN 'High' THEN 'HIGH' ELSE priority END"
    )
    op.execute(
        "UPDATE tasks SET status = CASE status "
        "WHEN 'Todo' THEN 'TODO' WHEN 'In Progress' THEN 'IN_PROGRESS' "
        "WHEN 'Completed' THEN 'COMPLETED' ELSE status END"
    )
    op.execute("UPDATE tasks SET progress = 100 WHERE status = 'COMPLETED'")
    op.execute(
        "UPDATE tasks SET assigned_at = created_at "
        "WHERE assigned_to IS NOT NULL AND assigned_at IS NULL"
    )

    with op.batch_alter_table("tasks") as batch_op:
        batch_op.alter_column(
            "created_by",
            existing_type=sa.Integer(),
            nullable=False,
        )
        batch_op.create_check_constraint(
            "ck_tasks_priority",
            "priority IN ('LOW', 'MEDIUM', 'HIGH')",
        )
        batch_op.create_check_constraint(
            "ck_tasks_status",
            "status IN ('TODO', 'IN_PROGRESS', 'COMPLETED')",
        )
        batch_op.create_check_constraint(
            "ck_tasks_progress",
            "progress >= 0 AND progress <= 100",
        )


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_constraint("ck_tasks_priority", type_="check")
        batch_op.drop_constraint("ck_tasks_status", type_="check")
        batch_op.drop_constraint("ck_tasks_progress", type_="check")

    op.execute(
        "UPDATE tasks SET priority = CASE priority "
        "WHEN 'LOW' THEN 'Low' WHEN 'MEDIUM' THEN 'Medium' "
        "WHEN 'HIGH' THEN 'High' ELSE priority END"
    )
    op.execute(
        "UPDATE tasks SET status = CASE status "
        "WHEN 'TODO' THEN 'Todo' WHEN 'IN_PROGRESS' THEN 'In Progress' "
        "WHEN 'COMPLETED' THEN 'Completed' ELSE status END"
    )

    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_index("ix_tasks_created_by")
        batch_op.drop_constraint("fk_tasks_created_by_users", type_="foreignkey")
        batch_op.drop_column("created_by")
        batch_op.drop_column("assigned_at")
        batch_op.drop_column("progress")
        batch_op.drop_column("updated_at")
        batch_op.create_check_constraint(
            "ck_tasks_priority",
            "priority IN ('Low', 'Medium', 'High')",
        )
        batch_op.create_check_constraint(
            "ck_tasks_status",
            "status IN ('Todo', 'In Progress', 'Completed')",
        )
