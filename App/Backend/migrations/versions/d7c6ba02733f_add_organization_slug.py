"""Add organization slug

Revision ID: d7c6ba02733f
Revises: 735bbbcf2f1b
Create Date: 2026-07-24 22:09:27.451713

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd7c6ba02733f'
down_revision = '735bbbcf2f1b'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    # Add nullable first so any pre-existing Organization rows (from prior
    # deployments this migration might run against) don't immediately
    # violate NOT NULL before they've been backfilled — same two-step
    # pattern as 735bbbcf2f1b's organization_id backfill.
    op.add_column("organizations", sa.Column("slug", sa.String(length=200), nullable=True))

    conn.execute(
        sa.text(
            "UPDATE organizations SET slug = 'org-' || id::text WHERE slug IS NULL"
        )
    )

    op.alter_column("organizations", "slug", nullable=False)
    op.create_index(
        op.f("ix_organizations_slug"), "organizations", ["slug"], unique=True
    )


def downgrade():
    op.drop_index(op.f("ix_organizations_slug"), table_name="organizations")
    op.drop_column("organizations", "slug")
