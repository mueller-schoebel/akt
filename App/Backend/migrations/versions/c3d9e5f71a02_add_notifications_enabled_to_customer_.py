"""add notifications_enabled to customer_account (default bind)

HAP-43: a single boolean flag on CustomerAccount controlling whether the
account receives Web Push notifications (currently: the "you won"
notification — the only notification type this app sends). Lives on the
default bind alongside customer_account/push_subscription, never in a
per-org schema.

Revision ID: c3d9e5f71a02
Revises: b8e4f6a20d31
Create Date: 2026-09-03 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c3d9e5f71a02'
down_revision = 'b8e4f6a20d31'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('customer_account', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'notifications_enabled',
                sa.Boolean(),
                server_default=sa.text('true'),
                nullable=False,
                comment='Whether the account receives Web Push notifications (HAP-43).',
            )
        )


def downgrade():
    with op.batch_alter_table('customer_account', schema=None) as batch_op:
        batch_op.drop_column('notifications_enabled')
