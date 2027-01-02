"""add raffle_items_on_single_day to donators

Also adds ``draw_result.single_day_donator_ids``: which donors the rule
applied to in a draw (NULL for existing draws).

Org-bind migration (applies to every organization schema via
``flask migrate-org-schemas``); chains onto the current org head.

Revision ID: b4e7d1f92a68
Revises: f6b2d9c4e871
Create Date: 2027-01-01 10:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'b4e7d1f92a68'
down_revision = 'f6b2d9c4e871'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('donators', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'raffle_items_on_single_day',
                sa.Boolean(),
                server_default=sa.text('false'),
                nullable=False,
            )
        )
    with op.batch_alter_table('draw_result', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'single_day_donator_ids',
                sa.JSON(),
                nullable=True,
                comment='Donors whose prizes were drawn on one day; NULL = not recorded',
            )
        )


def downgrade():
    with op.batch_alter_table('draw_result', schema=None) as batch_op:
        batch_op.drop_column('single_day_donator_ids')
    with op.batch_alter_table('donators', schema=None) as batch_op:
        batch_op.drop_column('raffle_items_on_single_day')
