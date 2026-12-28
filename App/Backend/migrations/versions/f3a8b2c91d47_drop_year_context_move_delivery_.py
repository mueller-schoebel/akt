"""Drop year_context, move delivery_methods to a plain year column

AT-142: "current year" was modeled as a single mutable, shared-per-org
YearContext row (session/UI state persisted as global server state) and
delivery_methods held a foreign key into it. This drops year_context
entirely and gives delivery_methods a plain `year` integer column,
matching every other year-scoped table (items, winning_number, ...).

Revision ID: f3a8b2c91d47
Revises: 58f604d5f3e2
Create Date: 2026-08-05 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f3a8b2c91d47'
down_revision = '58f604d5f3e2'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('delivery_methods', sa.Column('year', sa.Integer(), nullable=True))

    op.execute(
        "UPDATE delivery_methods dm SET year = yc.current_year "
        "FROM year_context yc WHERE dm.year_id = yc.id"
    )

    op.alter_column('delivery_methods', 'year', nullable=False)

    op.drop_constraint(
        'uq_delivery_method_year_name', 'delivery_methods', type_='unique'
    )
    op.drop_constraint(
        'delivery_methods_year_id_fkey', 'delivery_methods', type_='foreignkey'
    )
    with op.batch_alter_table('delivery_methods', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_delivery_methods_year_id'))
        batch_op.drop_column('year_id')

    op.create_unique_constraint(
        'uq_delivery_method_year_name', 'delivery_methods', ['year', 'name']
    )

    op.drop_table('year_context')


def downgrade():
    op.create_table(
        'year_context',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('current_year', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    op.execute(
        "INSERT INTO year_context (current_year, updated_at) "
        "SELECT DISTINCT year, now() FROM delivery_methods"
    )

    op.add_column(
        'delivery_methods',
        sa.Column('year_id', sa.Integer(), nullable=True, comment='Foreign key to year context'),
    )
    op.execute(
        "UPDATE delivery_methods dm SET year_id = yc.id "
        "FROM year_context yc WHERE dm.year = yc.current_year"
    )
    op.alter_column('delivery_methods', 'year_id', nullable=False)

    op.drop_constraint(
        'uq_delivery_method_year_name', 'delivery_methods', type_='unique'
    )
    op.create_foreign_key(
        'delivery_methods_year_id_fkey',
        'delivery_methods',
        'year_context',
        ['year_id'],
        ['id'],
        ondelete='CASCADE',
    )
    with op.batch_alter_table('delivery_methods', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_delivery_methods_year_id'), ['year_id'], unique=False
        )
        batch_op.drop_column('year')

    op.create_unique_constraint(
        'uq_delivery_method_year_name', 'delivery_methods', ['year_id', 'name']
    )
