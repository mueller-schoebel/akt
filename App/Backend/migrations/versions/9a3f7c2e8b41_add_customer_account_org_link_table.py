"""Add customer_account_org_link table (default bind)

HAP-45: a global index of which organizations a CustomerAccount has
claimed a prize in — lives on the default bind alongside customer_account
and push_subscription, never in a per-org schema. Populated at claim time
(WinningNumberClaimService.claim_winning_number) and read by the cross-org
"my prizes" endpoint to know which orgs to query without scanning every
org's schema.

Revision ID: 9a3f7c2e8b41
Revises: c3d9e5f71a02
Create Date: 2026-09-03 10:00:00.000000

Rebased onto c3d9e5f71a02 (HAP-43, PR #420): both this migration and
c3d9e5f71a02 originally forked independently off b8e4f6a20d31 as sibling
heads (#420 and #421 branched at the same point) — #420 was opened first
and is expected to merge first, so this one is rebased onto it to keep
`dev`'s migration history linear rather than leaving two heads.

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '9a3f7c2e8b41'
down_revision = 'c3d9e5f71a02'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'customer_account_org_link',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('customer_account_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('first_claimed_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['customer_account_id'], ['customer_account.id'], ondelete='CASCADE'
        ),
        sa.ForeignKeyConstraint(
            ['organization_id'], ['organizations.id'], ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'customer_account_id', 'organization_id', name='uq_customer_account_org_link'
        ),
    )
    op.create_index(
        op.f('ix_customer_account_org_link_customer_account_id'),
        'customer_account_org_link',
        ['customer_account_id'],
    )
    op.create_index(
        op.f('ix_customer_account_org_link_organization_id'),
        'customer_account_org_link',
        ['organization_id'],
    )


def downgrade():
    op.drop_index(
        op.f('ix_customer_account_org_link_organization_id'),
        table_name='customer_account_org_link',
    )
    op.drop_index(
        op.f('ix_customer_account_org_link_customer_account_id'),
        table_name='customer_account_org_link',
    )
    op.drop_table('customer_account_org_link')
