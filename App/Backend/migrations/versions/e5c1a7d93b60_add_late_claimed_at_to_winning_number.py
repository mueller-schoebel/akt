"""add late_claimed_at to winning_number

Org-bind migration (applies to every organization schema via
``flask migrate-org-schemas``); chains onto the current org head. Existing
rows stay NULL: the time of earlier claims was never stored.

Revision ID: e5c1a7d93b60
Revises: 9c1e5d7a3b42
Create Date: 2026-12-29 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e5c1a7d93b60'
down_revision = '9c1e5d7a3b42'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('winning_number', schema=None) as batch_op:
        batch_op.add_column(sa.Column('late_claimed_at', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('winning_number', schema=None) as batch_op:
        batch_op.drop_column('late_claimed_at')
