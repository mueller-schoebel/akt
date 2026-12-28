"""Add organization_id to user

Revision ID: 735bbbcf2f1b
Revises: 84a21b38fb38
Create Date: 2026-07-24 09:54:35.386705

"""
import uuid

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '735bbbcf2f1b'
down_revision = '84a21b38fb38'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    op.add_column("user", sa.Column("organization_id", sa.Uuid(), nullable=True))

    existing_org = conn.execute(sa.text("SELECT id FROM organizations LIMIT 1")).fetchone()
    has_users = conn.execute(sa.text('SELECT 1 FROM "user" LIMIT 1')).fetchone()

    if has_users and not existing_org:
        default_org_id = uuid.uuid4()
        conn.execute(
            sa.text(
                "INSERT INTO organizations (id, name, created_at) "
                "VALUES (:id, :name, now())"
            ),
            {"id": default_org_id, "name": "Default Organization"},
        )
        existing_org = (default_org_id,)

    if has_users:
        conn.execute(
            sa.text(
                'UPDATE "user" SET organization_id = :org_id WHERE organization_id IS NULL'
            ),
            {"org_id": existing_org[0]},
        )

    op.alter_column("user", "organization_id", nullable=False)
    op.create_foreign_key(
        "fk_user_organization_id", "user", "organizations", ["organization_id"], ["id"]
    )

    op.drop_index("ix_user_username", table_name="user")
    op.drop_index("ix_user_email", table_name="user")
    op.create_unique_constraint(
        "uq_user_org_username", "user", ["organization_id", "username"]
    )
    op.create_unique_constraint("uq_user_org_email", "user", ["organization_id", "email"])
    op.create_index("ix_user_username", "user", ["username"])
    op.create_index("ix_user_email", "user", ["email"])


def downgrade():
    # Data-dependent: this recreates GLOBAL unique indexes on username/email.
    # If two organizations have each accumulated a user with the same
    # username or email (now-legal under the composite per-org constraints
    # this migration adds), re-creating the old global unique indexes below
    # will fail with a uniqueness violation. That's inherent to widening a
    # constraint and then narrowing it back — resolve any such duplicates
    # (rename/merge) before downgrading past this revision.
    op.drop_index("ix_user_email", table_name="user")
    op.drop_index("ix_user_username", table_name="user")
    op.drop_constraint("uq_user_org_email", "user", type_="unique")
    op.drop_constraint("uq_user_org_username", "user", type_="unique")
    op.create_index("ix_user_username", "user", ["username"], unique=True)
    op.create_index("ix_user_email", "user", ["email"], unique=True)
    op.drop_constraint("fk_user_organization_id", "user", type_="foreignkey")
    op.drop_column("user", "organization_id")
