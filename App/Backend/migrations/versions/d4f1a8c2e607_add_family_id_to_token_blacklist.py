"""add family_id to token_blacklist (AT-326)

Revision ID: d4f1a8c2e607
Revises: b8d2f5a17c63
Create Date: 2026-10-19 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd4f1a8c2e607'
down_revision = 'b8d2f5a17c63'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('token_blacklist', schema=None) as batch_op:
        batch_op.add_column(sa.Column('family_id', sa.String(length=36), nullable=True))
        batch_op.create_index(batch_op.f('ix_token_blacklist_family_id'), ['family_id'], unique=False)


def downgrade():
    with op.batch_alter_table('token_blacklist', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_token_blacklist_family_id'))
        batch_op.drop_column('family_id')
