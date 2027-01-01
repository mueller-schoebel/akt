#!/usr/bin/env python3
"""DB-index gate (AT-318): every foreign key and every tenant/year column has an index.

Introspects the schemas that ``flask db upgrade`` and ``flask migrate-org-schemas``
produced (``DATABASE_URL``, migrated to head). The migration files are not parsed:
they are Python (batch operations, raw SQL, helper functions), so a static replay
would be fragile, while the reflected catalog shows every index however it was
created.

A table is covered by its primary key, a unique constraint, or a plain index (not
partial, not an expression), in each case by its leading column(s):

* a foreign key needs a covering key whose leading columns are exactly the foreign
  key's columns, in any order (a composite key is checked as a whole);
* a scope column (``SCOPE_COLUMNS``) needs a covering key whose FIRST column it is,
  on every table that has it, foreign key or not.

Two branches as in the migration checks: ``default`` (schema ``public``) and ``org``
(every org schema, named like ``app/core/anonymize/schema_audit.py`` names them; the
schemas come from the same migrations, their findings are merged).

Known gaps live in ``.ratchets/db-index-baseline.json`` and may only shrink: a new
gap fails, an entry that is covered again fails until it is removed, and a change
may not add an entry that its base ref (``--base-ref``, ``origin/dev`` by default;
the release PR into main passes ``origin/main``) does not have.

    python3 scripts/check_db_indexes.py                  # gate (exit 1 on a violation)
    python3 scripts/check_db_indexes.py --write-baseline # create, or shrink, the baseline
    make -C App/Backend db-index-baseline                # same, via App/Backend/Makefile

Exit codes: 0 ok, 1 gate violation, 2 setup problem (no DATABASE_URL, no org schema,
unreadable baseline or base ref, database unreachable).
"""

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

REPO_ROOT = Path(__file__).resolve().parents[3]
BASELINE_FILE = REPO_ROOT / ".ratchets" / "db-index-baseline.json"
BASELINE_REPO_PATH = ".ratchets/db-index-baseline.json"
DEFAULT_BASE_REF = "origin/dev"
BRANCHES = ("default", "org")
# Same pattern as ORG_SCHEMA_PATTERN in app/core/anonymize/schema_audit.py (keep in sync).
ORG_SCHEMA_PATTERN = re.compile(r"^org_[0-9a-f]{8}(_[0-9a-f]{4}){4}[0-9a-f]{8}$")
# Tenant (organization) and year scoping columns; see
# Docs/documentation/specs/platform/multi-org/multi-org-db-model.md and .semgrep/tenant-*.
SCOPE_COLUMNS = frozenset({"organization_id", "org_id", "year_id", "year"})


class GateError(Exception):
    """A setup problem (exit 2), not a gate violation."""


@dataclass(frozen=True, order=True)
class Finding:
    """One gap. ``target`` is a scope column name or ``fk(col, col)``."""

    branch: str
    table: str
    target: str


@dataclass(frozen=True)
class TableModel:
    """What the gate needs from one reflected table."""

    columns: frozenset[str]
    foreign_keys: tuple[tuple[str, ...], ...]
    # Leading columns of the primary key, unique constraints and usable indexes.
    covering: tuple[tuple[str, ...], ...]


def leading_columns(names: list[str | None]) -> tuple[str, ...]:
    """Plain leading columns of an index; an expression (``None``) ends the run."""
    cols: list[str] = []
    for name in names:
        if name is None:
            break
        cols.append(name)
    return tuple(cols)


def reflect_tables(engine: Engine, schema: str) -> dict[str, TableModel]:
    """Return the table model of every table in ``schema``."""
    insp = inspect(engine)
    tables: dict[str, TableModel] = {}
    for name in insp.get_table_names(schema=schema):
        covering: list[tuple[str, ...]] = [
            tuple(insp.get_pk_constraint(name, schema=schema)["constrained_columns"])
        ]
        covering += [
            tuple(u["column_names"])
            for u in insp.get_unique_constraints(name, schema=schema)
        ]
        for index in insp.get_indexes(name, schema=schema):
            if index.get("dialect_options", {}).get("postgresql_where"):
                continue  # partial: covers only the rows its predicate selects
            covering.append(leading_columns(index["column_names"]))
        tables[name] = TableModel(
            columns=frozenset(c["name"] for c in insp.get_columns(name, schema=schema)),
            foreign_keys=tuple(
                tuple(fk["constrained_columns"])
                for fk in insp.get_foreign_keys(name, schema=schema)
            ),
            covering=tuple(key for key in covering if key),
        )
    return tables


def _covered(cols: tuple[str, ...], covering: tuple[tuple[str, ...], ...]) -> bool:
    n = len(cols)
    return any(len(key) >= n and set(key[:n]) == set(cols) for key in covering)


def find_gaps(branch: str, tables: dict[str, TableModel]) -> set[Finding]:
    """Return the foreign keys and scope columns that no covering key leads with.

    A scope column that is a single-column foreign key is reported once, as the foreign
    key: both checks would test the same index.
    """
    gaps: set[Finding] = set()
    for table, model in tables.items():
        for fk in model.foreign_keys:
            if not _covered(fk, model.covering):
                gaps.add(Finding(branch, table, f"fk({', '.join(fk)})"))
        single_fk_cols = {fk[0] for fk in model.foreign_keys if len(fk) == 1}
        for col in (model.columns & SCOPE_COLUMNS) - single_fk_cols:
            if not any(key[0] == col for key in model.covering):
                gaps.add(Finding(branch, table, col))
    return gaps


def org_schema_names(schema_names: list[str]) -> list[str]:
    """Return the org schemas (``org_<uuid>``) among ``schema_names``, sorted."""
    return sorted(name for name in schema_names if ORG_SCHEMA_PATTERN.match(name))


def scan(engine: Engine) -> set[Finding]:
    """Return every gap in the ``public`` schema and in all ``org_<uuid>`` schemas."""
    default = reflect_tables(engine, "public")
    if not default:
        raise GateError(
            "public schema has no tables: run `flask db upgrade default@head` first"
        )
    org_schemas = org_schema_names(inspect(engine).get_schema_names())
    if not org_schemas:
        raise GateError(
            "no org_<uuid> schema: run `flask db upgrade default@head`, "
            "`python scripts/check_migration_db.py seed-org 1` and `flask migrate-org-schemas`"
        )
    gaps = find_gaps("default", default)
    for schema in org_schemas:
        gaps |= find_gaps("org", reflect_tables(engine, schema))
    return gaps


def parse_baseline(data: object) -> set[Finding]:
    """Return the findings a baseline document lists; malformed input is a setup error."""
    if not isinstance(data, dict) or set(data) - set(BRANCHES):
        raise GateError(f"baseline must be an object with keys from {list(BRANCHES)}")
    findings: set[Finding] = set()
    for branch in BRANCHES:
        tables = data.get(branch, {})
        if not isinstance(tables, dict):
            raise GateError(f"baseline '{branch}' must map table names to lists")
        for table, targets in tables.items():
            if not isinstance(targets, list) or not all(
                isinstance(t, str) for t in targets
            ):
                raise GateError(f"baseline {branch}.{table} must be a list of strings")
            findings |= {Finding(branch, table, target) for target in targets}
    return findings


def to_document(findings: set[Finding]) -> dict[str, dict[str, list[str]]]:
    """Serialise findings to the baseline layout ``{branch: {table: [target, ...]}}``."""
    doc: dict[str, dict[str, list[str]]] = {branch: {} for branch in BRANCHES}
    for f in sorted(findings):
        doc[f.branch].setdefault(f.table, []).append(f.target)
    return doc


def load_baseline(path: Path) -> set[Finding] | None:
    """Return the baseline findings, or None when the file does not exist."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise GateError(f"cannot read baseline {path}: {exc}") from exc
    try:
        return parse_baseline(json.loads(raw))
    except ValueError as exc:
        raise GateError(f"{path} is not valid JSON: {exc}") from exc


def committed_baseline(ref: str) -> set[Finding] | None:
    """Return the findings committed on ``ref``, or None when the file is not there yet."""

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
        )

    if git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0:
        raise GateError(
            f"cannot resolve {ref}; fetch it (CI: git fetch --depth=1 origin <base>) "
            "or pass --base-ref ''"
        )
    if git("cat-file", "-e", f"{ref}:{BASELINE_REPO_PATH}").returncode != 0:
        return None
    shown = git("show", f"{ref}:{BASELINE_REPO_PATH}")
    if shown.returncode != 0:
        raise GateError(
            f"cannot read {BASELINE_REPO_PATH} from {ref}: {shown.stderr.strip()}"
        )
    try:
        return parse_baseline(json.loads(shown.stdout))
    except ValueError as exc:
        raise GateError(f"{ref}:{BASELINE_REPO_PATH} is not valid JSON: {exc}") from exc


def _required_columns(target: str) -> str:
    return target[3:-1] if target.startswith("fk(") else target


def compare(
    gaps: set[Finding], baseline: set[Finding], base: set[Finding] | None
) -> list[str]:
    """Return the problems: new gaps, stale baseline entries, entries the base ref lacks."""
    errors: list[str] = []
    for f in sorted(gaps - baseline):
        errors.append(
            f"NEW gap {f.branch}.{f.table}: {f.target} has no covering index. Add an index "
            f"whose leading column(s) are {_required_columns(f.target)} (a migration); "
            "new gaps are not baselined"
        )
    for f in sorted(baseline - gaps):
        errors.append(
            f"STALE baseline entry {f.branch}.{f.table}: {f.target} is covered now; "
            "remove it (make -C App/Backend db-index-baseline)"
        )
    if base is not None:
        for f in sorted(baseline - base):
            errors.append(
                f"baseline entry {f.branch}.{f.table}: {f.target} is not in the base ref's "
                "baseline; the baseline may only shrink"
            )
    return errors


def write_baseline(gaps: set[Finding], path: Path) -> set[Finding]:
    """Write the gaps that still exist; an existing baseline is only ever shrunk."""
    existing = load_baseline(path)
    kept = gaps if existing is None else gaps & existing
    path.write_text(json.dumps(to_document(kept), indent=2) + "\n", encoding="utf-8")
    return kept


def run(args: argparse.Namespace) -> int:
    """Run the gate or write the baseline against ``DATABASE_URL``."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise GateError(
            "DATABASE_URL is not set (point it at a database migrated to head)"
        )
    try:
        engine = create_engine(url, hide_parameters=True)
        try:
            gaps = scan(engine)
        finally:
            engine.dispose()
    except SQLAlchemyError as exc:
        raise GateError(
            f"cannot introspect DATABASE_URL: {exc.__class__.__name__}: {exc}"
        ) from exc

    if args.write_baseline:
        kept = write_baseline(gaps, args.baseline)
        print(
            f"wrote {len(kept)} entr(y/ies) to {args.baseline}; "
            f"{len(gaps - kept)} new gap(s) not written: add the index instead"
        )
        return 0

    baseline = load_baseline(args.baseline) or set()
    base: set[Finding] | None = None
    if args.base_ref:
        base = committed_baseline(args.base_ref)
    else:
        print("note: --base-ref '' given, not comparing with the base ref's baseline")
    errors = compare(gaps, baseline, base)
    for error in errors:
        print(f"FAIL {error}")
    if errors:
        print(f"DB index gate: {len(errors)} problem(s), see above")
        return 1
    print(f"OK: {len(gaps)} known gap(s) in the baseline, none new, none stale")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse the command line and run; setup problems exit with 2."""
    parser = argparse.ArgumentParser(description="DB-index gate (AT-318)")
    parser.add_argument(
        "--write-baseline",
        action="store_true",
        help="create the baseline, or shrink it to the gaps that still exist",
    )
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE)
    parser.add_argument(
        "--base-ref",
        default=DEFAULT_BASE_REF,
        help="ref whose committed baseline must not lack an entry this one has "
        "(the PR's base branch); '' skips that comparison",
    )
    try:
        return run(parser.parse_args(argv))
    except GateError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
