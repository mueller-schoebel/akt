"""Add usage_events table (default bind)

AT-154: self-hosted, aggregate-only product-usage events (draw started,
item/donor/customer created, login) for the Super-Admin dashboard. Lives
on the default bind, not any org's own schema, since stats are read
across every organization at once. No personal data — no user id, no
customer/donor reference.

Revision ID: 764d7ac0e719
Revises: b8e4f6a20d31
Create Date: 2026-09-04 08:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '764d7ac0e719'
down_revision = 'b8e4f6a20d31'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'usage_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(length=50), nullable=False),
        sa.Column('org_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('year', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_usage_events_event_type'), 'usage_events', ['event_type'])
    op.create_index(op.f('ix_usage_events_org_id'), 'usage_events', ['org_id'])
    op.create_index(op.f('ix_usage_events_created_at'), 'usage_events', ['created_at'])


def downgrade():
    op.drop_index(op.f('ix_usage_events_created_at'), table_name='usage_events')
    op.drop_index(op.f('ix_usage_events_org_id'), table_name='usage_events')
    op.drop_index(op.f('ix_usage_events_event_type'), table_name='usage_events')
    op.drop_table('usage_events')
