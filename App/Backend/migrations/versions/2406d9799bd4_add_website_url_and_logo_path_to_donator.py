"""add website_url and logo_path to donator

Revision ID: 2406d9799bd4
Revises: b7d2e9a4c813
Create Date: 2026-09-18 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2406d9799bd4'
down_revision = 'b7d2e9a4c813'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('donators', schema=None) as batch_op:
        batch_op.add_column(sa.Column('website_url', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('logo_path', sa.String(length=255), nullable=True))


def downgrade():
    with op.batch_alter_table('donators', schema=None) as batch_op:
        batch_op.drop_column('logo_path')
        batch_op.drop_column('website_url')
