"""Change day to draw_date in DrawAssignment

Revision ID: 78eae003c38b
Revises: d069ae23bfa8
Create Date: 2025-11-25 15:24:25.102759

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

# revision identifiers, used by Alembic.
revision = '78eae003c38b'
down_revision = 'd069ae23bfa8'
branch_labels = None
depends_on = None


def upgrade():
    # Step 1: Drop the old constraint
    with op.batch_alter_table('draw_assignments', schema=None) as batch_op:
        batch_op.drop_constraint('check_day_range', type_='check')
    
    # Step 2: Add new draw_date column as nullable first
    with op.batch_alter_table('draw_assignments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('draw_date', sa.Date(), nullable=True, comment='Draw date in format YYYY-12-DD (e.g. 2024-12-01)'))
    
    # Step 3: Migrate data from day to draw_date
    # Get the connection to execute raw SQL
    connection = op.get_bind()
    
    # For each row, convert day (1-24) to draw_date (YYYY-12-DD)
    # Get the year from draw_result table
    if connection.dialect.name == 'postgresql':
        connection.execute(sa.text("""
            UPDATE draw_assignments
            SET draw_date = CAST(
                (SELECT dr.year::text || '-12-' || lpad(draw_assignments.day::text, 2, '0')
                 FROM draw_result dr
                 WHERE dr.id = draw_assignments.draw_result_id)
                AS DATE
            )
        """))
    else:
        connection.execute(sa.text("""
            UPDATE draw_assignments
            SET draw_date = date(
                (SELECT dr.year || '-12-' || printf('%02d', draw_assignments.day)
                 FROM draw_result dr
                 WHERE dr.id = draw_assignments.draw_result_id)
            )
        """))
    
    # Step 4: Make draw_date NOT NULL and drop day column
    with op.batch_alter_table('draw_assignments', schema=None) as batch_op:
        batch_op.alter_column('draw_date', nullable=False)
        batch_op.create_index(batch_op.f('ix_draw_assignments_draw_date'), ['draw_date'], unique=False)
        batch_op.drop_column('day')


def downgrade():
    # Note: This downgrade will lose precision - dates will be converted back to day numbers
    with op.batch_alter_table('draw_assignments', schema=None) as batch_op:
        # Add day column as nullable first
        batch_op.add_column(sa.Column('day', sa.INTEGER(), nullable=True))
    
    # Extract day from draw_date
    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        connection.execute(sa.text("""
            UPDATE draw_assignments
            SET day = CAST(EXTRACT(DAY FROM draw_date) AS INTEGER)
        """))
    else:
        connection.execute(sa.text("""
            UPDATE draw_assignments
            SET day = CAST(strftime('%d', draw_date) AS INTEGER)
        """))
    
    # Make day NOT NULL and drop draw_date
    with op.batch_alter_table('draw_assignments', schema=None) as batch_op:
        batch_op.alter_column('day', nullable=False)
        batch_op.drop_index(batch_op.f('ix_draw_assignments_draw_date'))
        batch_op.drop_column('draw_date')
        batch_op.create_check_constraint('check_day_range', 'day >= 1 AND day <= 24')

