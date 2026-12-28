"""Add pending_change_request to draw_assignments (org bind)

HAP-23: holds a customer-submitted delivery method/address change that
needs organizer accept/reject once an assignment's status is no longer
"offen". NULL means there is no unresolved request.

Revision ID: d92b6f1c4a85
Revises: a1d5e8f04c73
Create Date: 2026-08-24 12:40:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd92b6f1c4a85'
down_revision = 'a1d5e8f04c73'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'draw_assignments',
        sa.Column('pending_change_request', sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_column('draw_assignments', 'pending_change_request')
