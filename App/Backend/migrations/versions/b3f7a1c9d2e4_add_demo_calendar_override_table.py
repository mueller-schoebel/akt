"""Add demo_calendar_override table (org bind)

HAP-26: per-org override of "today" for the public Advent calendar, used by
demo-org presenters. NULL simulated_date means "use the real date."

Revision ID: b3f7a1c9d2e4
Revises: f3a8b2c91d47
Create Date: 2026-08-24 08:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b3f7a1c9d2e4'
down_revision = 'f3a8b2c91d47'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'demo_calendar_override',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('simulated_date', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade():
    op.drop_table('demo_calendar_override')
