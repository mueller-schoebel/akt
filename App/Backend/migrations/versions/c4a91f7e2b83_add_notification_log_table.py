"""Add notification_log table (org bind)

HAP-28: marks one calendar day (real or CalendarClock-simulated) as
already push-notified, so the background trigger job (running on a short
interval) doesn't re-notify every subscriber on every tick for the same
day's winners.

Revision ID: c4a91f7e2b83
Revises: e3f7a9c2d156
Create Date: 2026-08-24 16:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c4a91f7e2b83'
down_revision = 'e3f7a9c2d156'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'notification_log',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('notified_date', sa.Date(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('notified_date'),
    )


def downgrade():
    op.drop_table('notification_log')
