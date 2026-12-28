"""Change year_id to year in year_metadata

Revision ID: cca043b19f69
Revises: 9107b6870df2
Create Date: 2025-11-23 18:36:10.191730

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = 'cca043b19f69'
down_revision = '9107b6870df2'
branch_labels = None
depends_on = None


def upgrade():
    # Simplified migration for SQLite: recreate table without foreign key
    # Step 1: Add new 'year' column with default value 0
    op.execute("ALTER TABLE year_metadata ADD COLUMN year INTEGER NOT NULL DEFAULT 0")
    
    # Step 2: Copy data from year_id to year (if there's any data)
    # Note: This assumes year_context.id corresponds to actual year values
    # If this is not the case, manual data migration might be needed
    op.execute("UPDATE year_metadata SET year = year_id WHERE year_id IS NOT NULL")
    
    # Step 3: SQLite doesn't support dropping columns directly in ALTER TABLE
    # We need to recreate the table
    op.execute("""
        CREATE TABLE year_metadata_new (
            id INTEGER PRIMARY KEY,
            year INTEGER NOT NULL UNIQUE,
            highest_ticket_number INTEGER NOT NULL,
            max_double_winners INTEGER NOT NULL DEFAULT 0,
            max_triple_winners INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL
        )
    """)
    
    # Copy data to new table
    op.execute("""
        INSERT INTO year_metadata_new (id, year, highest_ticket_number, max_double_winners, max_triple_winners, created_at, updated_at)
        SELECT id, year, highest_ticket_number, max_double_winners, max_triple_winners, created_at, updated_at
        FROM year_metadata
    """)
    
    # Drop old table and rename new one
    op.execute("DROP TABLE year_metadata")
    op.execute("ALTER TABLE year_metadata_new RENAME TO year_metadata")


def downgrade():
    # Reverse migration: recreate with year_id
    op.execute("""
        CREATE TABLE year_metadata_new (
            id INTEGER PRIMARY KEY,
            year_id INTEGER NOT NULL UNIQUE,
            highest_ticket_number INTEGER NOT NULL,
            max_double_winners INTEGER NOT NULL DEFAULT 0,
            max_triple_winners INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL,
            FOREIGN KEY (year_id) REFERENCES year_context(id)
        )
    """)
    
    op.execute("""
        INSERT INTO year_metadata_new (id, year_id, highest_ticket_number, max_double_winners, max_triple_winners, created_at, updated_at)
        SELECT id, year, highest_ticket_number, max_double_winners, max_triple_winners, created_at, updated_at
        FROM year_metadata
    """)
    
    op.execute("DROP TABLE year_metadata")
    op.execute("ALTER TABLE year_metadata_new RENAME TO year_metadata")
