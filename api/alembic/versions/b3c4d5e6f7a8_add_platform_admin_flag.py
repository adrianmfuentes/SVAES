"""add is_platform_admin, separate platform admin from organization role

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
"""
from alembic import op
import sqlalchemy as sa

revision = "b3c4d5e6f7a8"
down_revision = "a2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user",
        sa.Column("is_platform_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute("""UPDATE "user" SET is_platform_admin = true, role = 'OPERATOR' WHERE role = 'ADMIN'""")
    # ADMIN nunca es un rol de organización.
    op.execute("UPDATE user_membership SET role = 'MANAGER' WHERE role = 'ADMIN'")


def downgrade() -> None:
    op.execute("""UPDATE "user" SET role = 'ADMIN' WHERE is_platform_admin""")
    op.drop_column("user", "is_platform_admin")
