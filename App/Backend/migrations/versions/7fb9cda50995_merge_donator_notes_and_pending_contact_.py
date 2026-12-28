"""merge donator notes and pending contact change org heads

Revision ID: 7fb9cda50995
Revises: 1288a329088d, e206dc76f843
Create Date: 2026-09-02 11:35:32.044130

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7fb9cda50995'
down_revision = ('1288a329088d', 'e206dc76f843')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
