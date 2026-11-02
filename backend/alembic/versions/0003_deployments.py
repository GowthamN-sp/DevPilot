"""Add deployment intelligence records."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_deployments"
down_revision = "0002_integrations"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    if inspect(bind).has_table("deployments"):
        return
    op.create_table(
        "deployments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("service_id", sa.Integer(), sa.ForeignKey("services.id", ondelete="SET NULL"), nullable=True),
        sa.Column("provider", sa.String(30), nullable=False, server_default="vercel"),
        sa.Column("provider_deployment_id", sa.String(255), nullable=False),
        sa.Column("provider_project_id", sa.String(255), nullable=False, server_default=""),
        sa.Column("provider_project_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("deployment_url", sa.String(2048), nullable=False, server_default=""),
        sa.Column("target", sa.String(40), nullable=False, server_default=""),
        sa.Column("state", sa.String(40), nullable=False, server_default="unknown"),
        sa.Column("repository", sa.String(500), nullable=False, server_default=""),
        sa.Column("repository_id", sa.Integer(), nullable=True),
        sa.Column("branch", sa.String(255), nullable=False, server_default=""),
        sa.Column("commit_sha", sa.String(64), nullable=False, server_default=""),
        sa.Column("commit_message", sa.Text(), nullable=False, server_default=""),
        sa.Column("commit_author", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("release_assessment", sa.String(40), nullable=False, server_default="not_assessed"),
        sa.Column("release_summary", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("owner_id", "provider", "provider_deployment_id",
                           name="uq_deployment_owner_provider_external_id"),
    )
    for column in ("owner_id", "project_id", "service_id", "state", "repository", "commit_sha", "created_at"):
        op.create_index(f"ix_deployments_{column}", "deployments", [column])

def downgrade():
    bind = op.get_bind()
    if inspect(bind).has_table("deployments"):
        for column in ("created_at", "commit_sha", "repository", "state", "service_id", "project_id", "owner_id"):
            op.drop_index(f"ix_deployments_{column}", table_name="deployments")
        op.drop_table("deployments")
