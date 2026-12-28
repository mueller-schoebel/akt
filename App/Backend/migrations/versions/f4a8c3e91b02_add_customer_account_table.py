"""Add customer_account table (default bind)

HAP-22: a global, organization-independent PWA login (Account Mode),
spanning multiple orgs — lives on the default bind alongside User/SuperAdmin,
never in a per-org schema.

Revision ID: f4a8c3e91b02
Revises: 2d32c19fadce
Create Date: 2026-08-24 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f4a8c3e91b02'
down_revision = '2d32c19fadce'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'customer_account',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('first_name', sa.String(length=100), nullable=True),
        sa.Column('last_name', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_customer_account_email'),
        'customer_account',
        ['email'],
        unique=True,
    )


def downgrade():
    op.drop_index(op.f('ix_customer_account_email'), table_name='customer_account')
    op.drop_table('customer_account')
