"""Encrypt claim_secret at rest, add a deterministic lookup hash (org bind)

A DB dump previously exposed every unclaimed ticket's claim_secret in
plaintext. Replace the plaintext UUID column with an encrypted token
(claim_secret_encrypted) plus a deterministic keyed hash
(claim_secret_lookup_hash) used for equality lookups at claim time —
Fernet ciphertext is randomized per call, so it can't be queried on
directly.

There is no way to encrypt existing plaintext rows in raw SQL (the
encryption key and Fernet's implementation live in application code,
not the database), so this migration assumes no rows exist yet with
meaningful plaintext secrets to preserve — true for every environment
this codebase has been deployed to so far. Any pre-existing row is
deleted; regenerate winning numbers for the affected year afterward if
needed.

Revision ID: a1b2c3d4e5f6
Revises: 7fb9cda50995
Create Date: 2026-09-02 17:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1b2c3d4e5f6'
down_revision = '7fb9cda50995'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("DELETE FROM winning_number")

    op.drop_index(op.f('ix_winning_number_claim_secret'), table_name='winning_number')
    op.drop_column('winning_number', 'claim_secret')

    op.add_column(
        'winning_number', sa.Column('claim_secret_encrypted', sa.Text(), nullable=False)
    )
    op.add_column(
        'winning_number',
        sa.Column('claim_secret_lookup_hash', sa.String(length=64), nullable=False),
    )
    op.create_index(
        op.f('ix_winning_number_claim_secret_lookup_hash'),
        'winning_number',
        ['claim_secret_lookup_hash'],
        unique=True,
    )


def downgrade():
    # Same irreversibility as the upgrade: an encrypted/hashed secret
    # can't be turned back into the old plaintext column without the
    # application-level key, so existing rows are deleted here too.
    op.execute("DELETE FROM winning_number")

    op.drop_index(
        op.f('ix_winning_number_claim_secret_lookup_hash'), table_name='winning_number'
    )
    op.drop_column('winning_number', 'claim_secret_lookup_hash')
    op.drop_column('winning_number', 'claim_secret_encrypted')

    op.add_column(
        'winning_number', sa.Column('claim_secret', sa.Uuid(), nullable=True)
    )
    op.create_index(
        op.f('ix_winning_number_claim_secret'),
        'winning_number',
        ['claim_secret'],
        unique=True,
    )
