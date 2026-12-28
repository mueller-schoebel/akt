"""add token_version to user, super_admin, customer_account (AT-348)

Revision ID: a3c7e9f1b248
Revises: d4f1a8c2e607
Create Date: 2026-10-23 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a3c7e9f1b248'
down_revision = 'd4f1a8c2e607'
branch_labels = None
depends_on = None

TABLES = ('user', 'super_admin', 'customer_account')


def upgrade():
    for table in TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column('token_version', sa.Integer(), nullable=False, server_default='0'))


def downgrade():
    for table in TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column('token_version')
