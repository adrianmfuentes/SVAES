"""add INCOMPLETA release status

Revision ID: a2b3c4d5e6f7
Revises: t0u1v2w3x4y5
"""
from alembic import op

revision = 'a2b3c4d5e6f7'
down_revision = 't0u1v2w3x4y5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE release_status ADD VALUE IF NOT EXISTS 'INCOMPLETA'")


def downgrade() -> None:
    # PostgreSQL no permite quitar valores de un enum; el valor queda sin uso.
    pass
