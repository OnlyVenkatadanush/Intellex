"""add discovery_cache to notebooks

Revision ID: 8c2e4b10a9d2
Revises: 7f4b1a92c301
Create Date: 2026-12-25 14:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8c2e4b10a9d2"
down_revision: Union[str, Sequence[str], None] = "7f4b1a92c301"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("notebooks", sa.Column("discovery_cache", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("notebooks", "discovery_cache")
