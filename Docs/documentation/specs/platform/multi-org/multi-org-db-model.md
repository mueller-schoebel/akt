# Multi-Org Hybrid DB Model (AT-149)

Design for AT-149, the foundation story of AT-66. Agreed during sparring on 2026-07-23. See `Docs/documentation/specs/platform/multi-org/multi-org-readiness-epic-planning.md` for epic-level sequencing/scope context.

This is a clean restart; no code is reused from the discarded PR #267/#268, though their phase sequencing (engine factory & org-context → Organization model & migration → `organization_id` on business models) is carried forward as this design's implementation order.

## Current state (baseline)

- Single global `SQLAlchemy` instance / single `Base` (`App/Backend/app/__init__.py`), no per-tenant engine, no shared model base/mixin.
- `User` model (`app/features/membership/auth/domain/user_model.py`): `id, username, email, password_hash, is_active, role, created_at, last_login`. `username`/`email` are globally unique today.
- "Year-based multi-tenancy" is row-level only: a singleton `YearContext` table plus a `year` column on `Item`/`WinningNumber`/`DrawResult` (not on `Block`/`Donator`).
- No `organization_id`, no schema-per-tenant mechanism anywhere in the codebase today.
- No production single-tenant data needs to be preserved (test/demo data only) — this is a clean schema rebuild, not a data migration project.

## 0. Test strategy: switch backend tests to real Postgres

The existing backend test suite (`app/conftest.py`, Makefile `test` target, `.github/workflows/tests.yml` `backend-tests`/`integration-tests` jobs) runs against SQLite (`sqlite:///:memory:` / `sqlite:///test.db`). SQLite has no `CREATE SCHEMA` / multi-schema concept, so it cannot exercise this design's core mechanism at all. Tests are switched to a real Postgres service (matching `App/docker-compose.yml`'s `postgres:16-alpine`, user/db `tombola`/`tombola`, password from `POSTGRES_PASSWORD`) — both locally (Makefile) and in CI (GitHub Actions `services:` block). This is a prerequisite, not optional: every other section of this design is untestable without it.

## 0.1 Two migration histories via `__bind_key__`

Business models get `__bind_key__ = "org"` (Flask-SQLAlchemy's built-in multi-metadata mechanism — `db.metadatas["org"]` becomes a separate `MetaData` from the default/shared one). This cleanly separates "shared schema" tables (`Organization`, `User`, `SuperAdmin`, default bind) from "org schema" tables (`Item`, `Block`, `Customer`, `WinningNumber`, `Donator`, `DrawResult`, `DrawAssignment`, `YearContext`, `"org"` bind) at the metadata level, which `alembic`'s autogenerate can target independently.

Flask-Migrate's built-in `--multidb` mode is **not** used as-is: it assumes each bind maps to exactly one static, pre-configured database URL — it has no concept of "replay this bind's migrations against N runtime-determined schemas." Instead, a custom migration-runner function applies the `"org"` bind's Alembic revision history programmatically (via Alembic's Python API, not the `flask db upgrade` CLI) once per organization, overriding the connection's `schema_translate_map` to the org's schema for that run. The `"org"` bind's revisions themselves stay schema-agnostic (`schema=None`), so the exact same revision script runs unmodified against every org schema.

## Two implementation plans (execution split)

Given the depth of the Alembic/multi-schema mechanics above, AT-149 is implemented as two sequential plans rather than one:

- **Plan A — Foundation** (this doc's §0, §2's shared-schema models only): Postgres test/CI switch, `Organization`/`User.organization_id`/`SuperAdmin` models + shared-schema migration. Deliberately does **not** touch the business models (`Item`, `Customer`, etc.) or introduce `__bind_key__` yet — assigning a bind key without a configured engine for it makes Flask-SQLAlchemy raise immediately on every query against those tables, which would break the entire existing app/test suite for the (multi-day) gap until Plan B lands. Plan A therefore leaves the whole existing app working exactly as before, with `Organization`/`SuperAdmin` sitting alongside it, unused.
- **Plan B — Schema mechanics** (§0.1, §1, §3, §4, §5, §6): `__bind_key__ = "org"` split on business models, engine factory with `schema_translate_map`, org-schema migration runner, `create_organization` bootstrap service, startup rollout loop, restricted DSGVO DB role. All land together in one plan since they're interdependent — the bind-key split is only safe to introduce simultaneously with the mechanism that makes it resolvable. Builds on Plan A.

## 1. Schema mechanism: SQLAlchemy `schema_translate_map`

Models keep a single, schema-agnostic declarative `Base`/metadata (org-scoped tables declared without an explicit `schema=`). Each organization gets its own dedicated SQLAlchemy `Engine` (per the already-decided Engine-per-Org architecture with `QueuePool`, see the AT-66-DB scaling rule). At creation, each org engine is configured with:

```python
engine = create_engine(DATABASE_URL, poolclass=QueuePool, ...)
engine = engine.execution_options(schema_translate_map={None: f"org_{organization.id}"})
```

Queries against org-scoped models run unmodified; SQLAlchemy rewrites the unqualified schema to the org's schema at execution time — for Core/ORM constructs (`Table`-driven queries, DDL). No per-model dynamic `__table_args__`.

**Amendment (discovered during Plan B implementation):** `schema_translate_map` only rewrites Core/ORM constructs — it has no visibility into raw `text()` SQL, which Postgres resolves via the connection's `search_path` instead. Each org engine therefore also sets `connect_args={"options": f"-csearch_path={schema_name}"}` alongside `schema_translate_map`, so both query styles resolve correctly to the org's schema. This updates the original "no `search_path` session state" statement above — it turned out to be necessary, not avoidable, once raw SQL entered the picture (e.g. `CREATE SCHEMA`/probe queries in tests, and potentially future raw-SQL application code). Core/ORM-only consumers (ordinary business-model queries, Alembic's autogenerated DDL) would have worked with `schema_translate_map` alone; the `search_path` addition is what makes raw SQL safe too, at negligible cost since each org already gets its own dedicated `Engine`/connection pool (no cross-org connection reuse to worry about).

## 2. Data model split

**Shared schema** (`public`, one Postgres schema for all orgs):

- `Organization` — **UUID primary key** (used directly to derive the Postgres schema name, see §3), `name`, `created_at`.
- `User` — org-bound admin/user account. Gains `organization_id` (UUID FK, **NOT NULL** — every `User` row belongs to exactly one org).
- `SuperAdmin` — **new, fully separate model/table**. Per the epic's 2026-07-23 decision, the Super Admin is role-less and org-independent with its own global auth layer — **not** a `User` row with a null org. Minimal fields: `id, username, email, password_hash, created_at`. Auth flow/JWT specifics are AT-150's concern.

**Org schema** (`org_<uuid>`, one per organization): `Item`, `Block`, `Customer`, `WinningNumber`, `Donator`, `DrawResult`, `DrawAssignment`, and **`YearContext`** (moves out of being a global singleton — each org has its own "current year", which is the correct domain semantics since two clubs are not necessarily in the same yearly cycle).

**Uniqueness change:** `User.username`/`User.email` drop their global unique constraints in favor of composite constraints `(organization_id, username)` and `(organization_id, email)` — two organizations may reuse the same username/email independently.

## 3. Schema naming convention

`org_<uuid>`, where `<uuid>` is `Organization.id` itself (UUID is the primary key, not a side field) — e.g. `org_3fa85f64-5717-4562-b3fc-2c963f66afa6` (hyphens stripped/replaced as needed to satisfy Postgres identifier rules). Rationale: the schema name is a pure DB-internal implementation detail never exposed via API/URL, so this isn't an anti-enumeration measure — it just avoids maintaining two identifiers per org, and IDs never need to be predictable in the first place since nothing derives correctness from them being sequential.

## 4. Org bootstrapping: atomic `create_organization` service

A single transactional service call, owned entirely by AT-149:

1. Insert `Organization` row (shared schema).
2. `CREATE SCHEMA org_<uuid>`.
3. Run all Alembic migrations against the new schema (via the `schema_translate_map` mechanism from §1).
4. Insert the first `User` row (org-bound, `role="admin"`) + any org-membership bookkeeping needed.

Any failed step rolls back the whole operation — no orphaned schema or org-without-admin state. AT-150 builds on top of this only to decide *how* the first admin receives their credentials (temp password vs. invite email) — that delivery mechanism is out of scope here.

## 5. Migration rollout for existing orgs

The backend already auto-applies pending Alembic migrations on startup (see "Automatic migrations on startup" in project memory). This is extended with a loop: after applying shared-schema migrations, iterate over all `Organization` rows and apply the same pending migrations to each `org_<uuid>` schema via `schema_translate_map`. Acceptable at the current/expected scale (see AT-66-DB scaling rule: this whole per-org-engine approach is revisited only past >50 orgs + >500MB memory + verified `search_path`/pooling overhead).

## 6. DSGVO enforcement: defense in depth

Two layers, not one:

- **Application logic:** Super-Admin-facing routes/services never open a row-level query against an org schema — only aggregate queries (counts, sums) needed for the org overview dashboard (AT-151's concern to build the actual dashboard; AT-149 just needs to make sure the underlying DB access path supports this).
- **Database:** the Postgres role used by the Super-Admin part of the application has **no `SELECT` grant on any `org_<uuid>` schema** — only on the shared schema (and later, an aggregate/materialized view if AT-151 needs one). This means even a code bug in the Super Admin code path cannot leak row-level org data, because the DB connection itself is incapable of reading it.

## Out of scope (deferred to later sparring)

- **AT-150:** JWT claim structure (how `org_id` / Super-Admin status is encoded), invite-flow mechanics, credential delivery for bootstrapped org admins.
- **AT-151:** hard- vs. soft-delete of an organization, live-computed vs. materialized aggregate statistics.
- **AT-152:** demo-org template mechanics, auto-delete scheduling.

## Implementation order (carried forward from the discarded attempt's sequencing)

1. `Organization`, `User.organization_id` (+ composite unique constraints), `SuperAdmin` models and their shared-schema migration.
2. Engine factory (per-org `Engine` with `schema_translate_map` + `QueuePool`) and a minimal org-context mechanism (a contextvar/`g`-based "current org" holder, populated directly in tests/services for now — request-derived population from JWT is AT-150's job).
3. Move `Item`, `Block`, `Customer`, `WinningNumber`, `Donator`, `DrawResult`, `DrawAssignment`, `YearContext` onto the org-scoped `Base`/metadata; generate their migration(s) to run per org schema.
4. `create_organization` atomic bootstrapping service (§4).
5. Startup migration rollout loop over existing orgs (§5).
6. Restricted Postgres role for the Super Admin DB connection (§6).
