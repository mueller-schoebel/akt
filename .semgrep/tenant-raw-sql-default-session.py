# Test cases for tenant-raw-sql-default-session (run: cd .semgrep && semgrep --test .).
from sqlalchemy import text

from app import db
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.db.org_engine import get_org_engine


def bad(year):
    # ruleid: tenant-raw-sql-default-session
    db.session.execute(text("SELECT * FROM items WHERE year = :y"), {"y": year})
    # ruleid: tenant-raw-sql-default-session
    db.session.execute(text("delete from winning_number where year = :y"), {"y": year})
    query = text("UPDATE customer SET email = NULL")
    # ruleid: tenant-raw-sql-default-session
    db.session.execute(query)
    with db.engine.begin() as conn:
        # ruleid: tenant-raw-sql-default-session
        conn.execute(text('INSERT INTO "donators" (name) VALUES (:n)'), {"n": "x"})


def ok(org_id, schema):
    # ok: tenant-raw-sql-default-session
    db.session.execute(text("SELECT 1"))
    # ok: tenant-raw-sql-default-session
    db.session.execute(text("SELECT id FROM organizations"))
    session = get_current_org_session()
    # ok: tenant-raw-sql-default-session
    session.execute(text("SELECT * FROM items"))
    with get_org_engine(org_id).connect() as conn:
        # ok: tenant-raw-sql-default-session
        conn.execute(text("SELECT count(*) FROM customer"))
    with db.engine.connect() as conn:
        # ok: tenant-raw-sql-default-session
        conn.execute(text(f'SELECT id FROM "{schema}"."items"'))
