"""add raffle_as_single_block to items

Org-bind migration (applies to every organization schema via
``flask migrate-org-schemas``); chains onto the current org head.

Revision ID: 9c1e5d7a3b42
Revises: 2406d9799bd4
Create Date: 2026-10-16 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9c1e5d7a3b42'
down_revision = '2406d9799bd4'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('items', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'raffle_as_single_block',
                sa.Boolean(),
                server_default=sa.text('false'),
                nullable=False,
            )
        )


def downgrade():
    with op.batch_alter_table('items', schema=None) as batch_op:
        batch_op.drop_column('raffle_as_single_block')
