"""Add organization deleted_at

Revision ID: 0349f5a54afe
Revises: d7c6ba02733f
Create Date: 2026-07-25 22:24:04.830714

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0349f5a54afe'
down_revision = 'd7c6ba02733f'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "organizations",
        sa.Column(
            "deleted_at",
            sa.DateTime(),
            nullable=True,
            comment="Soft-delete timestamp; NULL means active. Hard-deleted 30 days after this is set (see the APScheduler job in app/core/shared/jobs/org_retention.py).",
        ),
    )


def downgrade():
    op.drop_column("organizations", "deleted_at")
