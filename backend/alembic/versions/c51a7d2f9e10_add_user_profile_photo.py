"""Add user profile photos.

Revision ID: c51a7d2f9e10
Revises: f38b2a1c9d74
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


revision: str = "c51a7d2f9e10"
down_revision: Union[str, Sequence[str], None] = "f38b2a1c9d74"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    photo_type = sa.Text().with_variant(mysql.MEDIUMTEXT(), "mysql")
    op.add_column("users", sa.Column("profile_photo", photo_type, nullable=True))


def downgrade() -> None:
    op.drop_column("users", "profile_photo")
