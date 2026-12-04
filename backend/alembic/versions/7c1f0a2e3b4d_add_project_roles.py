"""Add project-scoped roles and reconcile owner memberships.

Revision ID: 7c1f0a2e3b4d
Revises: dbf3994e0941
"""
from typing import Sequence, Union

from alembic import op


revision: str = "7c1f0a2e3b4d"
down_revision: Union[str, Sequence[str], None] = "dbf3994e0941"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("project_members") as batch_op:
        batch_op.drop_constraint("ck_project_members_role", type_="check")

    op.execute(
        "UPDATE project_members SET role = 'MEMBER' "
        "WHERE role IN ('Member', 'Owner')"
    )
    op.execute(
        "UPDATE project_members SET role = 'OWNER' "
        "WHERE EXISTS ("
        "SELECT 1 FROM projects "
        "WHERE projects.id = project_members.project_id "
        "AND projects.owner_id = project_members.user_id"
        ")"
    )
    op.execute(
        "INSERT INTO project_members (project_id, user_id, role, joined_at) "
        "SELECT projects.id, projects.owner_id, 'OWNER', CURRENT_TIMESTAMP "
        "FROM projects "
        "WHERE NOT EXISTS ("
        "SELECT 1 FROM project_members "
        "WHERE project_members.project_id = projects.id "
        "AND project_members.user_id = projects.owner_id"
        ")"
    )

    with op.batch_alter_table("project_members") as batch_op:
        batch_op.create_check_constraint(
            "ck_project_members_role",
            "role IN ('OWNER', 'TEAM_LEAD', 'MEMBER')",
        )


def downgrade() -> None:
    with op.batch_alter_table("project_members") as batch_op:
        batch_op.drop_constraint("ck_project_members_role", type_="check")

    op.execute(
        "UPDATE project_members SET role = 'Member' "
        "WHERE role IN ('MEMBER', 'TEAM_LEAD')"
    )
    op.execute("UPDATE project_members SET role = 'Owner' WHERE role = 'OWNER'")

    with op.batch_alter_table("project_members") as batch_op:
        batch_op.create_check_constraint(
            "ck_project_members_role",
            "role IN ('Owner', 'Member')",
        )
