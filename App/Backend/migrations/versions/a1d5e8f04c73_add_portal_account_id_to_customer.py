"""Add portal_account_id to customer (org bind)

HAP-22: links an org-scoped Customer row to a global CustomerAccount once
the buyer registers/logs into the PWA and claims a winning number. No DB
FK (CustomerAccount lives on the default bind's shared schema, not this
org's schema) — enforced at the application layer. Unique (not just
indexed): a CustomerAccount gets at most one Customer row per org — NULL
is excluded from Postgres uniqueness checks, so any number of walk-in
Customer rows with no portal account can still coexist.

Revision ID: a1d5e8f04c73
Revises: c7e21fa6b8d1
Create Date: 2026-08-24 10:05:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1d5e8f04c73'
down_revision = 'c7e21fa6b8d1'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'customer', sa.Column('portal_account_id', sa.Uuid(), nullable=True)
    )
    op.create_index(
        op.f('ix_customer_portal_account_id'),
        'customer',
        ['portal_account_id'],
        unique=True,
    )


def downgrade():
    op.drop_index(op.f('ix_customer_portal_account_id'), table_name='customer')
    op.drop_column('customer', 'portal_account_id')
