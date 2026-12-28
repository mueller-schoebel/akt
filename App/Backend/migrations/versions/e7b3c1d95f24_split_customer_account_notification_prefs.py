"""split customer_account notification preference per type (default bind)

HAP-43 follow-up: a second, independently toggleable notification type
("a new door is open") joins the existing "you won" push, so the single
`notifications_enabled` flag becomes one flag per type:

- `notifications_enabled` is renamed to `notify_on_win` — existing values
  are kept as they are.
- `notify_on_door_open` is added, defaulting to false (opt-in): up to 24
  pushes per season is noticeably more than the win notification a
  customer originally agreed to.

Revision ID: e7b3c1d95f24
Revises: d4f8b2c76a91
Create Date: 2026-09-14 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e7b3c1d95f24'
down_revision = 'd4f8b2c76a91'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('customer_account', schema=None) as batch_op:
        batch_op.alter_column(
            'notifications_enabled',
            new_column_name='notify_on_win',
            existing_type=sa.Boolean(),
            existing_nullable=False,
            existing_server_default=sa.text('true'),
            comment='Whether the account receives the "you won" Web Push notification (HAP-43).',
        )
        batch_op.add_column(
            sa.Column(
                'notify_on_door_open',
                sa.Boolean(),
                server_default=sa.text('false'),
                nullable=False,
                comment='Whether the account receives the daily "new door open" Web Push notification (HAP-43).',
            )
        )


def downgrade():
    with op.batch_alter_table('customer_account', schema=None) as batch_op:
        batch_op.drop_column('notify_on_door_open')
        batch_op.alter_column(
            'notify_on_win',
            new_column_name='notifications_enabled',
            existing_type=sa.Boolean(),
            existing_nullable=False,
            existing_server_default=sa.text('true'),
            comment='Whether the account receives Web Push notifications (HAP-43).',
        )
