"""Add push_subscription table (default bind)

HAP-27: one row per browser/device Web Push subscription, tied to a
CustomerAccount. Lives on the default bind alongside customer_account,
never in a per-org schema — a single subscription covers every ticket
that account owns across every org.

Revision ID: b8e4f6a20d31
Revises: f4a8c3e91b02
Create Date: 2026-08-24 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = 'b8e4f6a20d31'
down_revision = 'f4a8c3e91b02'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'push_subscription',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('customer_account_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('endpoint', sa.Text(), nullable=False),
        sa.Column('p256dh', sa.String(length=255), nullable=False),
        sa.Column('auth', sa.String(length=255), nullable=False),
        sa.Column('user_agent', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['customer_account_id'], ['customer_account.id'], ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('endpoint'),
    )
    op.create_index(
        op.f('ix_push_subscription_customer_account_id'),
        'push_subscription',
        ['customer_account_id'],
    )


def downgrade():
    op.drop_index(
        op.f('ix_push_subscription_customer_account_id'), table_name='push_subscription'
    )
    op.drop_table('push_subscription')
