"""add user_permissions table

Revision ID: 2d32c19fadce
Revises: ac68335d781d
Create Date: 2026-08-05 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2d32c19fadce'
down_revision = 'ac68335d781d'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('user_permissions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('feature', sa.String(length=50), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'feature', name='uq_user_permissions_user_feature')
    )


def downgrade():
    op.drop_table('user_permissions')
