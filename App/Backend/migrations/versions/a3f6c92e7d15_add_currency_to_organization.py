"""add currency to organization

Revision ID: a3f6c92e7d15
Revises: e7b3c1d95f24
Create Date: 2026-09-17 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a3f6c92e7d15'
down_revision = 'e7b3c1d95f24'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('currency', sa.String(length=3), server_default=sa.text("'EUR'"), nullable=False, comment='ISO 4217 currency code used to label monetary amounts for this org.'))


def downgrade():
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.drop_column('currency')
