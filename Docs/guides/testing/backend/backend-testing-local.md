# Backend Testing - Local Run

This document covers local backend test execution and test script usage.

## Prerequisites

- Python 3.13+ (matching CI and the Docker image)
- Virtual environment
- Installed dependencies
- A local Postgres instance with the `tombola_test` database (see the
  [Workspace Setup Guide](../../setup/environment/workspace-setup.md)) —
  tests connect to real Postgres, not SQLite, because the app's
  schema-per-org architecture isn't SQLite-compatible
- `MAINTENANCE_DATABASE_URL` set explicitly (environment or
  `App/Backend/.env`, see `.env.example`) before running
  `scripts/ensure_test_db.py` or `make ci`. `scripts/ensure_test_db.py` and
  `scripts/create_super_admin_db_role.py` both refuse to run without it and
  never fall back to `localhost:5432`, which may be your dev database
  (#1010, #1000).
- `SUPER_ADMIN_DB_ROLE_PASSWORD` set the same way: `create_super_admin_db_role.py`
  creates the `super_admin_app` role with it and `super_admin_role_test.py` logs in
  with it. Neither has a default (#1141). The script never changes the password of an
  existing role; if yours was created with another value, run
  `ALTER ROLE super_admin_app PASSWORD '<value>'` once.

## Quick start

```bash
cd App/Backend

# Default: runs the whole suite in parallel (pytest-xdist, a RAM-aware
# worker count — see below, NOT "one worker per CPU") with coverage
# tracing OFF — this is the fast, low-memory path meant for everyday
# local/agent runs.
make test-quick
# or directly:
python scripts/run_tests.py

# Full run with coverage tracing (matches CI's gate, --cov-fail-under=75)
make test
# or directly:
python scripts/run_tests.py --coverage
```

`make test`/`make test-quick`'s names now describe the *coverage* choice,
not the parallelism — both run under pytest-xdist by default.

## Why coverage is opt-in and tests run in parallel by default

A full sequential run used to grow a single pytest process from ~14 GB to
~58 GB of virtual memory over the course of the suite — hundreds of tests
each creating and disposing a fresh SQLAlchemy Engine/QueuePool against
real Postgres, and glibc's malloc not reliably returning freed arenas to
the OS — which was severe enough to trigger the kernel OOM killer against
the whole machine, not just the test process.

`scripts/run_tests.py` addresses this several ways:

- **pytest-xdist by default, with a RAM-aware worker count — not
  `-n auto`**: splitting hundreds of tests across several shorter-lived
  processes means each one only accumulates a fraction of the
  Engine/QueuePool churn. `app/conftest.py`'s `app` fixture (and
  `draw_service_test.py`'s own override of it) give every worker its own
  Postgres schema, so parallel workers can't race on shared-table DDL or
  step on each other's rows — this is a property of the fixtures, not
  something to route around.

  Plain `-n auto` (pytest-xdist's own default, `os.cpu_count()` workers)
  was tried first and destabilized this project's WSL2 VM even though the
  kernel OOM killer never fired (confirmed via `/proc/vmstat`'s
  `oom_kill` counter and no reboot in `journalctl`) — `nproc` has no
  relationship to how much RAM is actually available, and each worker is
  a full Flask process with its own pooled Postgres connections, not a
  lightweight thread. `scripts/run_tests.py` instead derives a default
  from available memory (`_default_worker_count`, roughly
  `available_MB // 2048`, capped at 8 regardless of core count to keep
  total Postgres connections in a sane range against Postgres's own
  `max_connections=100`). Override with `BACKEND_TEST_WORKERS=<N>` for a
  fixed count, `BACKEND_TEST_WORKERS=auto` to opt back into
  `cpu_count()`-based scaling (e.g. on a machine with RAM to match its
  core count), or `--no-parallel` to run single-process like before.
- **Smaller connection pools for the two long-lived per-worker engines**
  (default + org bind — see `app/conftest.py`'s `_build_test_app`):
  `pool_size=3, max_overflow=5` instead of SQLAlchemy's production
  default (5 + 10). Measured empirically: a 12-worker run pushed
  Postgres's own backend processes to ~3.9 GB RSS combined — a real,
  worker-count-scaling memory cost on top of the Python-side savings
  above, and a separate reason not to just crank the worker count up.
- **Coverage tracing off by default**: `--cov` holds extra bookkeeping in
  memory for the whole run, on top of everything else. Local/agent runs
  don't need it; pass `--coverage` (or `--full`, an alias) when you do —
  `make test` and CI both already do this.
- **A per-process virtual-memory cap** (`RLIMIT_AS`, Linux/macOS only,
  `BACKEND_TEST_MEM_LIMIT_MB` env var, default 8192): a safety net
  independent of the above — even a single worker that somehow still
  leaks gets killed cleanly with a plain allocation failure once it
  crosses the cap, instead of being allowed to grow unbounded. This
  bounds a single runaway *process*; it doesn't bound the combined memory
  of every worker running at once, which is what the RAM-aware worker
  count above is for. Set to `0` to disable. Not available on Windows;
  see `scripts/run_tests.py`'s comments for what to use there instead.

Consider also installing `earlyoom` (or enabling `systemd-oomd`, where the
distro ships it) in a WSL2 distro used for backend development: the
kernel's own OOM killer only intervenes once the system is already
critically low on memory, and can pick an unrelated process (or the VM's
init) as its victim. `earlyoom` polls available memory/swap and
intervenes earlier and more predictably — complementary to, not a
replacement for, the measures above.

### Running with more workers on a bigger machine

The default is deliberately conservative. On a machine with RAM to spare
(and if Postgres's `max_connections` has headroom — check
`SHOW max_connections;`), scale up explicitly rather than assuming
`auto` is safe:

```bash
BACKEND_TEST_WORKERS=auto python scripts/run_tests.py    # cpu_count() workers
BACKEND_TEST_WORKERS=12 python scripts/run_tests.py       # a fixed count
BACKEND_TEST_MEM_LIMIT_MB=16384 python scripts/run_tests.py  # raise the per-process cap too, if needed
```

### Cross-suite lock with the frontend suite

`scripts/run_tests.py` and `App/Frontend/scripts/with-test-lock.cjs` (which
wraps `npm run test:run`/`test:coverage`) share a lock file
(`.test-run.lock`, repo root): starting a heavy backend run while a heavy
frontend run is already in progress (or vice versa) waits briefly, then
fails with a clear message instead of running both at once — each is
already RAM-heavy on its own (see above), and running both simultaneously
on top of whatever else is using memory is what caused a real VM crash on
2026-08-18.

The lock is skipped automatically in CI (`CI` env var — frontend and
backend jobs run in separate runners/containers there, nothing to
contend with) and via `--force` / `FORCE_TEST_RUN=1` for a deliberate
concurrent run. `--no-parallel` backend runs don't take the lock either —
a single process isn't the "heavy" case this guards against.

Both sides implement the same hand-rolled protocol (atomically create the
lock file, PID + label inside it, stale-PID cleanup) rather than a
locking library — Python's `filelock` and Node's `proper-lockfile` use
different, non-interoperable locking primitives, so a real lock from
either wouldn't reliably be seen by the other language on the same file.
See `_acquire_test_lock`'s docstring in `run_tests.py` for the full
reasoning.

## Common commands

### full tests with coverage

```bash
make test
# or:
python scripts/run_tests.py --coverage
```

### quick tests (no coverage, parallel — the default)

```bash
make test-quick
# or:
python scripts/run_tests.py
```

### single-process (no pytest-xdist)

```bash
python scripts/run_tests.py --no-parallel
```

### run single file

```bash
python scripts/run_tests.py --test app/features/membership/auth/api/routes_test.py
```

### verbose output

```bash
python scripts/run_tests.py --verbose
```

## Manual pytest run

```bash
cd App/Backend
source venv/bin/activate
export PYTHONPATH="$PWD"
export FLASK_ENV=testing
export SECRET_KEY=test-secret-key
export JWT_SECRET_KEY=test-jwt-secret-key
export TEST_DATABASE_URL=postgresql://tombola:<db-password>@localhost:5432/tombola_test
# -n auto here is cpu_count()-based (raw pytest-xdist, not run_tests.py's
# RAM-aware default) — fine for a manual one-off, but see the section
# above before relying on it as a habit.
pytest app/ -v -n auto --cov=app --cov-report=xml --cov-report=html
```
