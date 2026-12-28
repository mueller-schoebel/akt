"""demote legacy demo-org admins to the demo role, revoke their tokens (AT-152)

Demo orgs created before the AT-152 hardening hold a ``role = 'admin'``
user. ``DemoOrgService.get_demo_user`` demotes it lazily, but only when a
demo session starts, i.e. only while ``DEMO_ENABLED`` is on. With the flag
off, the old admin row and every token it ever issued stayed valid. This
data migration demotes every non-demo user of a demo org (soft-deleted ones
included) and bumps ``token_version`` so those tokens are rejected at once,
independent of the feature flag. The principal lookup also refuses such a
user from now on (``principal_lookup.REJECT_DEMO_ROLE``).

Default bind only: ``user`` and ``organizations`` live in the shared
schema, so ``migrate-org-schemas`` has nothing to do here.

Revision ID: c8e2a4f6d913
Revises: b5d2f8a1c364
Create Date: 2026-11-23 16:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'c8e2a4f6d913'
down_revision = 'b5d2f8a1c364'
branch_labels = None
depends_on = None

DEMO_ROLE = 'demo'


def upgrade():
    op.get_bind().execute(
        sa.text(
            'UPDATE "user" SET role = :demo, token_version = token_version + 1 '
            'WHERE role <> :demo '
            'AND organization_id IN (SELECT id FROM organizations WHERE is_demo)'
        ),
        {'demo': DEMO_ROLE},
    )


def downgrade():
    # Deliberately irreversible: re-promoting demo visitors to org admin would
    # reopen the hole this migration closes, and the old roles are not kept.
    pass
