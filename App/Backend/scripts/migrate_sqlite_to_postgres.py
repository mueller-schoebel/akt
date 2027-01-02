"""
Utility script to migrate data from SQLite to PostgreSQL.

Loads all records from the SQLite database and writes them to the
PostgreSQL database in topological dependency order. Resets Postgres
serial sequences afterwards.
"""

import os
import sys

# Setup backend root path in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import MetaData, Table, create_engine, inspect, make_url, text

from app import create_app, db
from app.core.shared.utils.db_error_log import log_text

# Setup Flask Application context
app = create_app()


def describe_target(database_url: str) -> str:
    """Return the host, port and database of a connection URL as ``host:port/database``."""
    url = make_url(database_url)
    host = url.host or "(default host)"
    port = f":{url.port}" if url.port else ""
    return f"{host}{port}/{url.database or ''}"


def migrate():
    """Migrate SQLite data to PostgreSQL."""
    sqlite_url = os.getenv("SQLITE_DATABASE_URL", "sqlite:////data/adventskalender.db")

    # In-memory or fallback sqlite url prefixing
    if not sqlite_url.startswith("sqlite://"):
        if sqlite_url.startswith("/"):
            sqlite_url = f"sqlite:///{sqlite_url}"
        else:
            sqlite_url = f"sqlite:///{sqlite_url}"

    with app.app_context():
        postgres_url = app.config["SQLALCHEMY_DATABASE_URI"]

        print("Starting database migration...")
        print(f"Source (SQLite): {sqlite_url}")
        print(f"Target (PostgreSQL): {describe_target(postgres_url)}")

        if "sqlite" in postgres_url:
            print("ERROR: Target database URL must be PostgreSQL, but got SQLite.")
            sys.exit(1)

        # Check if SQLite source database file exists
        sqlite_file_path = sqlite_url.replace("sqlite:///", "").replace("sqlite://", "")
        if sqlite_file_path != ":memory:" and not os.path.exists(sqlite_file_path):
            print(f"Source SQLite database file not found at: {sqlite_file_path}")
            print("Nothing to migrate. Skipping.")
            return

        try:
            sqlite_engine = create_engine(sqlite_url, hide_parameters=True)
            print("Connected to source SQLite database.")
        except Exception as e:
            print(f"ERROR: Could not connect to source SQLite database: {log_text(e)}")
            sys.exit(1)

        # The legacy SQLite file is a frozen snapshot and may predate schema changes
        # (added/renamed columns) that already exist in the current PostgreSQL schema.
        # Reflect each table's actual SQLite columns instead of assuming schema parity,
        # and only migrate the columns both sides share; PostgreSQL's own column
        # defaults fill in anything the legacy source doesn't have.
        sqlite_table_names = set(inspect(sqlite_engine).get_table_names())
        sqlite_metadata = MetaData()

        # Start migrating tables in topological order
        # db.metadata.sorted_tables returns tables sorted by dependency order
        for table in db.metadata.sorted_tables:
            table_name = table.name
            print(f"Migrating table: {table_name}...")

            if table_name not in sqlite_table_names:
                print(f"  -> Table '{table_name}' does not exist in source SQLite database. Skipping.")
                continue

            # 1. Read all rows from SQLite, limited to columns present on both sides
            try:
                sqlite_table = Table(table_name, sqlite_metadata, autoload_with=sqlite_engine)
                common_columns = [c for c in sqlite_table.columns if c.name in table.columns]
                missing_columns = [c.name for c in table.columns if c.name not in sqlite_table.columns]
                if missing_columns:
                    print(
                        f"  -> Source is missing columns {missing_columns}; "
                        "PostgreSQL defaults will be used for them."
                    )

                with sqlite_engine.connect() as conn:
                    result = conn.execute(sqlite_table.select().with_only_columns(*common_columns))
                    rows = [dict(row._mapping) for row in result]
            except Exception as e:
                print(f"ERROR: Failed to read from SQLite table '{table_name}': {log_text(e)}")
                sys.exit(1)

            if not rows:
                print(f"  -> Table '{table_name}' is empty. Skipping.")
                continue

            print(f"  -> Found {len(rows)} rows. Writing to PostgreSQL...")

            # 2. Write to PostgreSQL
            try:
                # Truncate/delete existing rows first just in case
                db.session.execute(table.delete())
                # Bulk insert
                db.session.execute(table.insert(), rows)
                db.session.commit()
                print(f"  -> Successfully migrated '{table_name}'.")
            except Exception as e:
                db.session.rollback()
                print(f"ERROR: Failed to write to PostgreSQL table '{table_name}': {log_text(e)}")
                sys.exit(1)

        # 3. Update PostgreSQL auto-increment sequences
        print("Resetting auto-increment sequences in PostgreSQL...")
        for table in db.metadata.sorted_tables:
            if "id" in table.columns:
                seq_query = f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), COALESCE(MAX(id), 1)) FROM \"{table.name}\""
                try:
                    db.session.execute(text(seq_query))
                    db.session.commit()
                    print(f"  -> Sequence reset for table '{table.name}'.")
                except Exception as e:
                    db.session.rollback()
                    # Some tables might not have standard serial sequences
                    print(f"  -> WARNING: Could not reset sequence for '{table.name}': {log_text(e)}")

        print("Database migration completed successfully!")


if __name__ == "__main__":
    migrate()
