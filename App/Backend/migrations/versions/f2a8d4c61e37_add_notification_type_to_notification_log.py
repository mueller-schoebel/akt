"""add notification_type to notification_log (org bind)

HAP-43 follow-up: a calendar day is now claimed once per notification
type ("win", "door_open") instead of once overall, so a failure sending
one type can't silently swallow the other. Existing rows were all written
by the win trigger and are backfilled as "win".

Revision ID: f2a8d4c61e37
Revises: a1b2c3d4e5f6
Create Date: 2026-09-14 12:05:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f2a8d4c61e37'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('notification_log', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'notification_type',
                sa.String(length=20),
                server_default='win',
                nullable=False,
            )
        )
        batch_op.drop_constraint('notification_log_notified_date_key', type_='unique')
        batch_op.create_unique_constraint(
            'uq_notification_log_date_type', ['notified_date', 'notification_type']
        )


def downgrade():
    # Collapsing back to one row per day: keep the "win" row where both
    # types were logged for the same day, so the old unique constraint fits.
    op.execute(
        "DELETE FROM notification_log WHERE notification_type <> 'win' "
        "AND notified_date IN (SELECT notified_date FROM notification_log "
        "WHERE notification_type = 'win')"
    )
    with op.batch_alter_table('notification_log', schema=None) as batch_op:
        batch_op.drop_constraint('uq_notification_log_date_type', type_='unique')
        batch_op.create_unique_constraint(
            'notification_log_notified_date_key', ['notified_date']
        )
        batch_op.drop_column('notification_type')
