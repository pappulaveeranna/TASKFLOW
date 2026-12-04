"""Add project activity history.

Revision ID: b87d49e206f1
Revises: a43d2c19b80e
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b87d49e206f1"
down_revision: Union[str, Sequence[str], None] = "a43d2c19b80e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "project_activity",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_project_activity_project_id",
        "project_activity",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        "ix_project_activity_task_id",
        "project_activity",
        ["task_id"],
        unique=False,
    )
    op.create_index(
        "ix_project_activity_actor_user_id",
        "project_activity",
        ["actor_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_project_activity_actor_user_id", table_name="project_activity")
    op.drop_index("ix_project_activity_task_id", table_name="project_activity")
    op.drop_index("ix_project_activity_project_id", table_name="project_activity")
    op.drop_table("project_activity")
