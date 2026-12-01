"""Phase 7 resume artifacts and outreach studio

Revision ID: 0002_phase7
Revises: 0001_initial
Create Date: 2026-12-01 00:05:00
"""
import sqlalchemy as sa
from alembic import op

revision = "0002_phase7"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resume_artifacts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("job_id", sa.String(length=36), sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("content_markdown", sa.Text(), nullable=False),
        sa.Column("source_fact_ids", sa.JSON(), nullable=False),
        sa.Column("missing_warnings", sa.JSON(), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "job_id", "version", name="uq_resume_artifact_version"),
    )
    op.create_index("ix_resume_artifacts_user_id", "resume_artifacts", ["user_id"])
    op.create_index("ix_resume_artifacts_job_id", "resume_artifacts", ["job_id"])

    op.create_table(
        "outreach_contacts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("role", sa.String(length=160), nullable=False),
        sa.Column("company", sa.String(length=255), nullable=False),
        sa.Column("profile_url", sa.String(length=2048), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("provenance", sa.String(length=300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_outreach_contacts_user_id", "outreach_contacts", ["user_id"])

    op.create_table(
        "outreach_drafts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("contact_id", sa.String(length=36), sa.ForeignKey("outreach_contacts.id"), nullable=False),
        sa.Column("job_id", sa.String(length=36), sa.ForeignKey("jobs.id"), nullable=True),
        sa.Column("template_type", sa.String(length=40), nullable=False),
        sa.Column("subject", sa.String(length=300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("source_fact_ids", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("gmail_ready", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_outreach_drafts_user_id", "outreach_drafts", ["user_id"])
    op.create_index("ix_outreach_drafts_contact_id", "outreach_drafts", ["contact_id"])
    op.create_index("ix_outreach_drafts_job_id", "outreach_drafts", ["job_id"])


def downgrade() -> None:
    op.drop_table("outreach_drafts")
    op.drop_table("outreach_contacts")
    op.drop_table("resume_artifacts")
