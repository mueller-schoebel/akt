"""add retention months to organization

Default-bind migration (AT-208): per-organization retention override for
customer and donor personal data; NULL falls back to the platform default.

Revision ID: b8d2f5a17c63
Revises: a3f6c92e7d15
Create Date: 2026-10-19 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b8d2f5a17c63'
down_revision = 'a3f6c92e7d15'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('customer_retention_months', sa.Integer(), nullable=True, comment='Months after season end until customer data is anonymized (AT-208). NULL = platform default, 0 = never.'))
        batch_op.add_column(sa.Column('donor_retention_months', sa.Integer(), nullable=True, comment='Months after season end until donor data is anonymized (AT-208). NULL = platform default, 0 = never.'))


def downgrade():
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.drop_column('donor_retention_months')
        batch_op.drop_column('customer_retention_months')
