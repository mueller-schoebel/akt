"""add preferred_delivery_method to customer (org bind)

HAP-44: a customer's default delivery method per org, chosen at claim
time or on the PWA's Konto screen, applied to newly drawn assignments.

Revision ID: b7d2e9a4c813
Revises: f2a8d4c61e37
Create Date: 2026-09-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7d2e9a4c813'
down_revision = 'f2a8d4c61e37'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'customer',
        sa.Column('preferred_delivery_method', sa.String(length=100), nullable=True),
    )


def downgrade():
    op.drop_column('customer', 'preferred_delivery_method')
