"""add pending_contact_change to customer

Revision ID: 1288a329088d
Revises: c4a91f7e2b83
Create Date: 2026-08-31 15:53:53.609415

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '1288a329088d'
down_revision = 'c4a91f7e2b83'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'customer',
        sa.Column('pending_contact_change', sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_column('customer', 'pending_contact_change')
