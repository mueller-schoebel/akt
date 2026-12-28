"""Add address_snapshot to draw_assignments (org bind)

HAP-24: freezes the shipping address (street/city/postal_code) at the
moment an assignment's status first moves away from "offen", so a later
address change on the shared Customer row (HAP-23) can't silently affect
an assignment already being processed. NULL until that first transition.

Revision ID: e3f7a9c2d156
Revises: d92b6f1c4a85
Create Date: 2026-08-24 13:20:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e3f7a9c2d156'
down_revision = 'd92b6f1c4a85'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'draw_assignments',
        sa.Column('address_snapshot', sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_column('draw_assignments', 'address_snapshot')
