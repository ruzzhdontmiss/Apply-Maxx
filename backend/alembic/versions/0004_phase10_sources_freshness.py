"""Phase 10 normalized job freshness fields and source registry

Revision ID: 0004_phase10
Revises: 0003_phase8
Create Date: 2026-12-01 13:20:00
"""
import sqlalchemy as sa
from alembic import op

revision = "0004_phase10"
down_revision = "0003_phase8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch_op:
        batch_op.add_column(sa.Column("apply_url", sa.String(length=2048), nullable=True))
        batch_op.add_column(sa.Column("location_normalized", sa.String(length=300), nullable=True))
        batch_op.add_column(sa.Column("description_hash", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("fingerprint", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("work_mode", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("experience_min", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("experience_max", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("salary_min", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("salary_max", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("salary_currency", sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("date_confidence", sa.String(length=30), nullable=False, server_default="unknown")
        )
        batch_op.add_column(sa.Column("date_source", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_jobs_location_normalized", ["location_normalized"])
        batch_op.create_index("ix_jobs_description_hash", ["description_hash"])
        batch_op.create_index("ix_jobs_fingerprint", ["fingerprint"])
        batch_op.create_index("ix_jobs_work_mode", ["work_mode"])
        batch_op.create_index("ix_jobs_posted_at", ["posted_at"])

    op.create_table(
        "job_source_states",
        sa.Column("provider", sa.String(length=40), primary_key=True),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("auth_status", sa.String(length=40), nullable=False),
        sa.Column("integration_method", sa.String(length=80), nullable=False),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("jobs_imported", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("health", sa.String(length=30), nullable=False, server_default="unknown"),
    )


def downgrade() -> None:
    op.drop_table("job_source_states")
    with op.batch_alter_table("jobs") as batch_op:
        for idx in [
            "ix_jobs_posted_at",
            "ix_jobs_work_mode",
            "ix_jobs_fingerprint",
            "ix_jobs_description_hash",
            "ix_jobs_location_normalized",
        ]:
            batch_op.drop_index(idx)
        for col in [
            "expires_at",
            "is_active",
            "date_source",
            "date_confidence",
            "first_seen_at",
            "salary_currency",
            "salary_max",
            "salary_min",
            "experience_max",
            "experience_min",
            "work_mode",
            "fingerprint",
            "description_hash",
            "location_normalized",
            "apply_url",
        ]:
            batch_op.drop_column(col)
