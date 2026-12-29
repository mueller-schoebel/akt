"""add data_origin to customer

Org-bind migration (applies to every organization schema via
``flask migrate-org-schemas``); chains onto the current org head. Existing
customers with a portal login were created by the customer app, the only code
that ever set the link. All others stay NULL (unknown): deleting a login
clears its link, so a missing link does not prove an entry by the organizer.

Revision ID: f6b2d9c4e871
Revises: d3b8f0a62c17
Create Date: 2026-12-29 16:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'f6b2d9c4e871'
down_revision = 'd3b8f0a62c17'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('customer', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'data_origin',
                sa.String(length=20),
                nullable=True,
                comment="Who created the customer: 'organizer' or 'customer'; NULL = unknown",
            )
        )
    op.execute(
        "UPDATE customer SET data_origin = 'customer' WHERE portal_account_id IS NOT NULL"
    )


def downgrade():
    with op.batch_alter_table('customer', schema=None) as batch_op:
        batch_op.drop_column('data_origin')
