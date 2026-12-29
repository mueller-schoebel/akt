"""add superseded_at to draw_result

Org-bind migration (applies to every organization schema via
``flask migrate-org-schemas``); chains onto the current org head. A year's
older draws are marked with the time of the draw that replaced them; the
newest draw of each year stays NULL. No row is removed.

Revision ID: d3b8f0a62c17
Revises: e5c1a7d93b60
Create Date: 2026-12-29 14:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd3b8f0a62c17'
down_revision = 'e5c1a7d93b60'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('draw_result', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'superseded_at',
                sa.DateTime(),
                nullable=True,
                comment='When a newer draw of the year replaced this one; NULL = current',
            )
        )
    op.execute(
        "UPDATE draw_result SET superseded_at = newer.next_draw_at "
        "FROM (SELECT id, LEAD(draw_at) OVER (PARTITION BY year ORDER BY draw_at, id) "
        "AS next_draw_at FROM draw_result) AS newer "
        "WHERE newer.id = draw_result.id AND newer.next_draw_at IS NOT NULL"
    )


def downgrade():
    with op.batch_alter_table('draw_result', schema=None) as batch_op:
        batch_op.drop_column('superseded_at')
