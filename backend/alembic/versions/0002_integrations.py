"""Add encrypted provider integrations.

Revision ID: 0002_integrations
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_integrations"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if inspect(bind).has_table("integrations"):
        return

    op.create_table(
        "integrations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("encrypted_token", sa.Text(), nullable=False),
        sa.Column("account_label", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "provider", name="uq_integration_owner_provider"),
    )
    op.create_index("ix_integrations_owner_id", "integrations", ["owner_id"])
    op.create_index("ix_integrations_provider", "integrations", ["provider"])


def downgrade():
    bind = op.get_bind()
    if not inspect(bind).has_table("integrations"):
        return
    op.drop_index("ix_integrations_provider", table_name="integrations")
    op.drop_index("ix_integrations_owner_id", table_name="integrations")
    op.drop_table("integrations")
