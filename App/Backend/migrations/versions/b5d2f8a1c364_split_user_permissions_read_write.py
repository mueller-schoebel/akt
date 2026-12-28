"""split user_permissions into read and write levels (AT-353)

Every legacy grant row ``feature = '<area>'`` becomes two rows
``'<area>:read'`` and ``'<area>:write'``, so every user keeps exactly the
access they had (a legacy grant covered the whole CRUD of its area).

Legacy ``users`` rows are dropped instead of converted: the ``users``
feature was never wired to any route, so it granted nothing, and AT-353
removes it from ``PERMISSION_FEATURES`` (user management stays admin-only,
owner decision 2026-10-29). Dropping the rows leaves no orphan grants.

Default bind only — ``user_permissions`` lives in the shared schema, so
``migrate-org-schemas`` has nothing to do here.

Revision ID: b5d2f8a1c364
Revises: a3c7e9f1b248
Create Date: 2026-10-29 12:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'b5d2f8a1c364'
down_revision = 'a3c7e9f1b248'
branch_labels = None
depends_on = None

LEVELS = ('read', 'write')
UNWIRED_LEGACY_FEATURES = ('users',)


def upgrade():
    bind = op.get_bind()
    bind.execute(
        sa.text("DELETE FROM user_permissions WHERE feature IN :unwired").bindparams(
            sa.bindparam('unwired', expanding=True)
        ),
        {'unwired': list(UNWIRED_LEGACY_FEATURES)},
    )
    for level in LEVELS:
        bind.execute(
            sa.text(
                "INSERT INTO user_permissions (user_id, feature, created_at) "
                "SELECT p.user_id, p.feature || :suffix, p.created_at "
                "FROM user_permissions p "
                "WHERE p.feature NOT LIKE '%:%' "
                "AND NOT EXISTS (SELECT 1 FROM user_permissions q "
                "WHERE q.user_id = p.user_id AND q.feature = p.feature || :suffix)"
            ),
            {'suffix': f':{level}'},
        )
    bind.execute(sa.text("DELETE FROM user_permissions WHERE feature NOT LIKE '%:%'"))


def downgrade():
    # Collapse back to one row per area. Only a write grant maps back to the
    # legacy full-CRUD grant; a read-only grant has no legacy equivalent and
    # is dropped rather than widened to write access.
    bind = op.get_bind()
    bind.execute(
        sa.text(
            "INSERT INTO user_permissions (user_id, feature, created_at) "
            "SELECT p.user_id, substr(p.feature, 1, length(p.feature) - 6), p.created_at "
            "FROM user_permissions p "
            "WHERE p.feature LIKE :write_pattern "
            "AND NOT EXISTS (SELECT 1 FROM user_permissions q "
            "WHERE q.user_id = p.user_id "
            "AND q.feature = substr(p.feature, 1, length(p.feature) - 6))"
        ),
        {'write_pattern': '%:write'},
    )
    bind.execute(sa.text("DELETE FROM user_permissions WHERE feature LIKE '%:%'"))
