#!/usr/bin/env python3
"""Database-backed migration checks (AT-251): drift and downgrade round-trip.

``flask db check`` cannot be used here: this project keeps two Alembic
branches (``default`` in ``public``, ``org`` in one ``org_<uuid>`` schema per
tenant), so no single database is ever at "all heads" and ``flask db check``
always aborts with "Target database is not up to date". This script runs the
same Alembic autogenerate comparison per branch instead.

Subcommands (all need DATABASE_URL pointing at a Postgres, plus the usual
FLASK_ENV/SECRET_KEY/JWT_SECRET_KEY; the default branch must be upgraded):

    seed-org [N]  create N organizations (default 1) so the org checks have a
                  schema to look at; ``flask migrate-org-schemas`` provisions it
    drift         fail if models differ from migrated default + every org schema
    roundtrip     downgrade default and every org schema to their floor, then
                  upgrade again (caller re-runs ``drift`` afterwards)

Downgrade floors are a documented exception, see ``DOWNGRADE_FLOORS``.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # noqa: E402

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import text

from app import create_app, db
from app.core.shared.db.org_engine import _schema_name, get_org_engine
from app.core.shared.db.org_migrations import _alembic_config, apply_org_migrations
from app.features.membership.organization.domain.organization_model import Organization

# Revisions the roundtrip downgrades to (never to base). Below these, a
# downgrade() is known to be unusable on Postgres, so "down to base" would
# fail for reasons outside any new migration. The check still catches every
# NEW migration whose downgrade() is broken.
#   default: 0f5d4fd8574b's downgrade() fails (ALTER year_metadata.id DROP
#            NOT NULL on a primary-key column), so cca043b19f69 and older
#            cannot be reached.
#   org:     baseline 58f604d5f3e2 (everything above it is reversible).
DOWNGRADE_FLOORS = {"default": "0f5d4fd8574b", "org": "58f604d5f3e2"}


def _other_bind_filter(own_key):
    """Return an include_object that hides tables of every bind except ``own_key``.

    Mirrors ``migrations/env.py``; all binds share one physical database.
    """
    foreign = {
        table
        for key, md in db.metadatas.items()
        if key != own_key
        for table in md.tables
    }

    def include_object(obj, name, type_, reflected, compare_to):
        return not (type_ == "table" and reflected and name in foreign)

    return include_object


# Drift that already exists on dev (found by the first run of this check,
# AT-251) and is tracked rather than silently fixed here: each needs its own
# migration with a data/risk review. Entries are printed on every run; any
# drift NOT listed here fails the check. Remove an entry when its migration
# lands (the check then also fails if an entry is no longer needed).
#   (default, remove_table, year_context): legacy org-bind table left in
#       public by the pre-split default baseline; no model owns it any more.
#   (org, add_index, ix_delivery_methods_year): DeliveryMethod.year is
#       index=True but f3a8b2c91d47 dropped ix_delivery_methods_year_id
#       without creating the replacement index.
KNOWN_DRIFT = {
    ("default", "remove_table", "year_context"),
    ("org", "add_index", "ix_delivery_methods_year"),
}


def _flatten(diff):
    for item in diff:
        if isinstance(item, list):
            yield from item
        else:
            yield item


def _classify(branch, diff):
    """Split a compare_metadata result into (new, known, comment_only_count)."""
    new, known, comments = [], [], 0
    for op in _flatten(diff):
        if op[0] == "modify_comment":
            comments += 1  # documentation-only; not structural drift
            continue
        name = getattr(op[1], "name", None) if len(op) > 1 else None
        (known if (branch, op[0], name) in KNOWN_DRIFT else new).append(op)
    return new, known, comments


def _diff(connection, bind_key, version_table):
    opts = {
        "include_object": _other_bind_filter(bind_key),
        "version_table": version_table,
        "compare_type": True,
    }
    ctx = MigrationContext.configure(connection, opts=opts)
    return compare_metadata(ctx, db.metadatas[bind_key])


def cmd_seed_org(count: int) -> int:
    """Insert ``count`` organizations."""
    for _ in range(count):
        suffix = uuid.uuid4().hex[:8]
        db.session.add(Organization(name=f"CI Org {suffix}", slug=f"ci-{suffix}"))
    db.session.commit()
    print(f"OK: seeded {count} organization(s)")
    return 0


def cmd_drift() -> int:
    """Compare models with the migrated schemas; return 1 on new drift."""
    results = []
    with db.engine.connect() as conn:
        results.append(
            ("default", "default (public)", _diff(conn, None, "alembic_version"))
        )
    for org in Organization.query.all():
        with get_org_engine(org.id).connect() as conn:
            diff = _diff(conn, "org", "alembic_version_org")
        results.append(("org", _schema_name(org.id), diff))
    failed, seen_known = False, set()
    for branch, target, diff in results:
        new, known, comments = _classify(branch, diff)
        seen_known.update((branch, k[0], getattr(k[1], "name", None)) for k in known)
        for op in known:
            print(
                f"KNOWN drift (tracked, see KNOWN_DRIFT) in {target}: {op[0]} {op[1]}"
            )
        if comments:
            print(f"note: {comments} comment-only difference(s) in {target} ignored")
        for op in new:
            failed = True
            print(f"DRIFT in {target}: {op}")
    stale = KNOWN_DRIFT - seen_known if any(r[0] == "org" for r in results) else set()
    for entry in sorted(stale):
        failed = True
        print(f"STALE KNOWN_DRIFT entry (drift is gone, remove it): {entry}")
    if failed:
        print("Create a migration (`flask db migrate`) or fix the model.")
        return 1
    print("OK: no new model/migration drift (default + org schemas)")
    return 0


def _org_command(org_id, fn, revision) -> None:
    schema = _schema_name(org_id)
    cfg = _alembic_config()
    with get_org_engine(org_id).connect() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        conn.commit()
        cfg.attributes["connection"] = conn
        fn(cfg, revision)
        conn.commit()


def cmd_roundtrip() -> int:
    """Downgrade to the floors, upgrade back to head."""
    rows = [(o.id, o.name, o.slug) for o in Organization.query.all()]
    orgs = [row[0] for row in rows]
    db.session.remove()
    downgrade(revision=DOWNGRADE_FLOORS["default"])
    for org_id in orgs:
        _org_command(org_id, command.downgrade, DOWNGRADE_FLOORS["org"])
    upgrade(revision="default@head")
    # Downgrading below the organization table's revision drops its rows; put
    # them back so the org schemas stay attached to a tenant.
    for org_id, name, slug in rows:
        db.session.add(Organization(id=org_id, name=name, slug=slug))
    db.session.commit()
    for org_id in orgs:
        apply_org_migrations(org_id)
    print(f"OK: downgrade/upgrade round-trip (default + {len(orgs)} org schema(s))")
    return 0


def main(argv: list[str]) -> int:
    """Dispatch a subcommand inside the app context."""
    with create_app("testing").app_context():
        if argv[:1] == ["seed-org"]:
            return cmd_seed_org(int(argv[1]) if len(argv) > 1 else 1)
        if argv[:1] == ["drift"]:
            return cmd_drift()
        if argv[:1] == ["roundtrip"]:
            return cmd_roundtrip()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
