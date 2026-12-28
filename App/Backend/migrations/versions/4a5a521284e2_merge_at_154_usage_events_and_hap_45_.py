"""merge AT-154 usage_events and HAP-45 customer_account_org_link heads

Revision ID: 4a5a521284e2
Revises: 764d7ac0e719, 9a3f7c2e8b41
Create Date: 2026-09-06 15:02:07.255518

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '4a5a521284e2'
down_revision = ('764d7ac0e719', '9a3f7c2e8b41')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
