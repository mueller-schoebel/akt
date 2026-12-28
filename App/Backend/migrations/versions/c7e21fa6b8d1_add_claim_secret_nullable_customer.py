"""Add claim_secret to winning_number, make customer_id nullable (org bind)

HAP-25: winning numbers can now be bulk-generated "blank" (no customer yet)
for print-shop export, each carrying a claim_secret UUID printed as a QR
code. Existing rows get a backfilled claim_secret so the column can be
NOT NULL + UNIQUE.

Revision ID: c7e21fa6b8d1
Revises: b3f7a1c9d2e4
Create Date: 2026-08-24 09:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c7e21fa6b8d1'
down_revision = 'b3f7a1c9d2e4'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        'winning_number', 'customer_id', existing_type=sa.Integer(), nullable=True
    )

    op.add_column(
        'winning_number', sa.Column('claim_secret', sa.Uuid(), nullable=True)
    )
    op.execute(
        "UPDATE winning_number SET claim_secret = gen_random_uuid() "
        "WHERE claim_secret IS NULL"
    )
    op.alter_column('winning_number', 'claim_secret', nullable=False)
    op.create_index(
        op.f('ix_winning_number_claim_secret'),
        'winning_number',
        ['claim_secret'],
        unique=True,
    )


def downgrade():
    # A blank (customer_id IS NULL) winning number has no meaning in the
    # pre-HAP-25 schema, where customer_id is required — deleting them is
    # the only sound reversal, and it does mean any bulk-generated tickets
    # not yet claimed are lost on downgrade. There is no way to "undo" this
    # migration without that loss once blank rows exist.
    op.execute("DELETE FROM winning_number WHERE customer_id IS NULL")

    op.drop_index(
        op.f('ix_winning_number_claim_secret'), table_name='winning_number'
    )
    op.drop_column('winning_number', 'claim_secret')
    op.alter_column(
        'winning_number', 'customer_id', existing_type=sa.Integer(), nullable=False
    )
