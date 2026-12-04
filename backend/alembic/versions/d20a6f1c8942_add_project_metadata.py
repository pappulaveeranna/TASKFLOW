"""Add project dates and optional metadata.

Revision ID: d20a6f1c8942
Revises: b87d49e206f1
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d20a6f1c8942"
down_revision: Union[str, Sequence[str], None] = "b87d49e206f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("projects") as batch_op:
        batch_op.add_column(sa.Column("project_key", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("start_date", sa.Date(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "priority",
                sa.String(length=10),
                server_default="MEDIUM",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("category", sa.String(length=100), nullable=True))

    op.execute(
        "UPDATE projects SET start_date = DATE(created_at) "
        "WHERE start_date IS NULL"
    )

    with op.batch_alter_table("projects") as batch_op:
        batch_op.alter_column(
            "start_date",
            existing_type=sa.Date(),
            nullable=False,
        )
        batch_op.create_check_constraint(
            "ck_projects_priority",
            "priority IN ('LOW', 'MEDIUM', 'HIGH')",
        )
        batch_op.create_unique_constraint(
            "uq_projects_project_key",
            ["project_key"],
        )


def downgrade() -> None:
    with op.batch_alter_table("projects") as batch_op:
        batch_op.drop_constraint("uq_projects_project_key", type_="unique")
        batch_op.drop_constraint("ck_projects_priority", type_="check")
        batch_op.drop_column("category")
        batch_op.drop_column("priority")
        batch_op.drop_column("start_date")
        batch_op.drop_column("project_key")
