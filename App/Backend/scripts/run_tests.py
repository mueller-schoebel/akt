#!/usr/bin/env python3
"""Cross-platform backend test runner."""

import atexit
import contextlib
import os
import subprocess
import sys
import time
from pathlib import Path

# Name of the cross-suite lock file (see _acquire_test_lock's docstring),
# created at the repo root — shared with App/Frontend/scripts/with-test-
# lock.cjs, which implements the identical protocol for frontend runs.
TEST_LOCK_FILENAME = ".test-run.lock"

# How long to wait for a contended lock before giving up. Deliberately
# short: this isn't meant to queue runs back-to-back (a full backend run
# can take well over a minute), just to catch the common case of starting
# a heavy run while another one *just* started, and fail fast with a clear
# message otherwise rather than hang indefinitely.
TEST_LOCK_TIMEOUT_S = 5
TEST_LOCK_POLL_INTERVAL_S = 0.5

# Default per-pytest-process virtual-memory cap (RLIMIT_AS), Linux/macOS only.
# See _build_memory_limit_preexec_fn's docstring for why this exists and why
# 8 GiB specifically: 4 GiB (a tighter first attempt) crashed a live xdist
# worker outright on default_bind_migration_cli_test.py, which fork()+execs a
# real `flask` subprocess — fork() briefly accounts the *parent* worker's
# entire current virtual size to the child, and a worker that's already
# processed a good chunk of the suite (with its own share of the
# Engine/QueuePool churn this whole cap exists to catch) can legitimately
# have grown enough to need real headroom above a bare-minimum cap. 8 GiB
# still catches a genuine runaway long before it threatens the rest of the
# system (the original incident reached ~58 GiB), while giving normal
# operation, including this subprocess-spawning test, room to breathe.
DEFAULT_MEM_LIMIT_MB = 8192

# Fallback pytest-xdist worker count when available memory can't be read
# (e.g. Windows, where os.sysconf isn't available). See
# _default_worker_count's docstring for how the RAM-aware default is
# actually computed on POSIX.
FALLBACK_WORKER_COUNT = 4

# Conservative per-worker memory budget used to derive the default worker
# count from available RAM (see _default_worker_count). Measured on this
# machine (18 GB WSL2 budget, `pytest -n <N>`, full suite): 12 workers used
# ~1.6 GB total across the Python worker processes (~130 MB each) plus
# ~3.9 GB across Postgres's own backend processes (~325 MB/worker) — real
# total usage was closer to ~500 MB/worker. 2048 MB/worker is deliberately
# well above that measured figure: it's a safety margin for spikier tests,
# other processes already running in the same WSL2 VM (docker containers,
# editors, etc. all share the same memory budget), and machines where
# per-connection Postgres overhead is higher than this dev box's.
MEM_PER_WORKER_MB = 2048

# Hard upper bound on the RAM-aware worker count, independent of how much
# memory is available — see _default_worker_count's docstring for the
# Postgres max_connections math this protects.
MAX_WORKER_COUNT = 8


def _available_memory_mb():
    """Return currently available physical memory in MB, or None if unknown.

    Returns:
        Available memory in MB (POSIX only, via os.sysconf), or None on
        platforms without SC_AVPHYS_PAGES (e.g. Windows) or if the value
        can't be determined.
    """
    try:
        avail_pages = os.sysconf("SC_AVPHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
    except (ValueError, OSError, AttributeError):
        return None
    return (avail_pages * page_size) // (1024 * 1024)


def _default_worker_count():
    """Compute a conservative, RAM-aware default pytest-xdist worker count.

    Returns:
        A worker count, as a string (pytest -n's expected format).

    Note:
        Deliberately NOT "auto" (pytest-xdist's own default, which maps to
        os.cpu_count()). A prior version of this script defaulted to
        "auto", which picked all 12 cores on this machine — that ran
        without the kernel OOM killer ever firing (confirmed via
        /proc/vmstat's oom_kill counter and journalctl showing no reboot),
        but still destabilized the WSL2 VM: 12 concurrent workers, each a
        full Flask process with its own Postgres connections, aren't
        bounded by CPU count at all, they're bounded by memory — and nproc
        has no relationship to how much RAM is available. WSL2's own
        memory budget (.wslconfig) is typically well below what "however
        many cores this machine has" would need if every worker's Postgres
        connections happen to spike memory at once (measured ~325 MB/worker
        on Postgres's side alone here, see MEM_PER_WORKER_MB — that number
        is deliberately more conservative than the raw measurement).

        Two independent caps, both computed against the *default* fallback
        rather than each other, so a low-memory machine and a low-core-count
        machine both get a sane answer:
        - RAM-based: available_memory_mb // MEM_PER_WORKER_MB.
        - Postgres connection safety: MAX_WORKER_COUNT (8) caps the count
          regardless of how much RAM is free. Each worker holds two
          long-lived pooled engines for the whole session (default + org
          bind, see app/conftest.py's _build_test_app) sized at pool_size=3/
          max_overflow=5 in the xdist case (see there for why) — 8 GB max
          per engine per worker — plus whatever short-lived per-org engine
          org_engine.py opens for the one test currently using
          test_organization. 8 workers x 2 long-lived engines x 8
          connections is 128 in the worst case where every pool is fully
          saturated at once, which doesn't happen in normal operation
          (pools only open connections on actual demand), but stays in a
          sane range relative to Postgres's own default max_connections
          (100) rather than scaling unbounded with core count.

        Set BACKEND_TEST_WORKERS=auto explicitly to opt back into
        cpu_count()-based scaling (e.g. on a machine with RAM to match its
        core count), or BACKEND_TEST_WORKERS=<N> for a fixed count.
    """
    cpu_count = os.cpu_count() or FALLBACK_WORKER_COUNT
    available_mb = _available_memory_mb()
    if available_mb is None:
        return str(min(FALLBACK_WORKER_COUNT, cpu_count))

    mem_based = max(1, available_mb // MEM_PER_WORKER_MB)
    return str(max(1, min(mem_based, cpu_count, MAX_WORKER_COUNT)))


def _is_pid_alive(pid):
    """Check whether a process with the given PID is currently running.

    Args:
        pid: The process id to check.

    Returns:
        True if a process with that PID exists (regardless of whether it's
        owned by the current user), False otherwise.
    """
    if sys.platform == "win32":
        import ctypes

        # PROCESS_QUERY_LIMITED_INFORMATION: the minimal access right that
        # still lets us test whether the handle can be opened at all,
        # without needing to actually own/debug the process.
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        return False

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # Exists, just owned by someone else — still alive.
        return True
    return True


def _acquire_test_lock(lock_path, label):
    """Acquire the cross-suite heavy-test-run lock, or explain why not.

    Args:
        lock_path: Path to the lock file (shared with the frontend's
            equivalent script — see TEST_LOCK_FILENAME).
        label: Short human-readable description of this run (e.g.
            "backend pytest, 4 workers"), written into the lock file and
            shown to whoever fails to acquire it next.

    Returns:
        True if the lock was acquired (caller must call
        _release_test_lock when done — register that via atexit before
        doing anything else, so it isn't skipped by an early exit), or
        False if it's held by another still-running process after waiting
        up to TEST_LOCK_TIMEOUT_S.

    Note:
        A full backend test run (this script) and a full frontend test
        run (App/Frontend/scripts/with-test-lock.cjs) are each RAM-heavy
        on their own (see _default_worker_count's docstring) — running
        both at once, on top of whatever else is using memory, is what
        actually destabilized the WSL2 VM this was built to prevent
        (2026-08-18). Neither language's native locking library was used
        here on purpose: Python's `filelock` and Node's `proper-lockfile`
        use different, non-interoperable locking primitives (OS advisory
        locks via flock()/fcntl() vs. an mtime-based staleness scheme), so
        the two languages wouldn't reliably see each other's lock on the
        same file. Atomically creating a file that doesn't yet exist
        (O_CREAT | O_EXCL, exposed identically as Python's `os.open` and
        Node's `fs.openSync(..., 'wx')`) is a primitive both languages
        share, so it's what's used instead — the file's content (just the
        holder's PID and a label) is only ever used for stale-lock
        detection and the contention error message, not for the locking
        itself.
    """
    deadline = time.monotonic() + TEST_LOCK_TIMEOUT_S
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w") as f:
                f.write(f"{os.getpid()}\n{label}\n")
            return True

        holder_pid, holder_label = None, "unknown"
        try:
            with open(lock_path, encoding="utf-8") as f:
                lines = f.read().splitlines()
            holder_pid = int(lines[0])
            holder_label = lines[1] if len(lines) > 1 else holder_label
        except (OSError, ValueError, IndexError):
            pass  # Lock file vanished or is malformed — treat as stale below.

        if holder_pid is not None and _is_pid_alive(holder_pid):
            if time.monotonic() >= deadline:
                print(
                    f"⚠️  Another heavy test run is already in progress "
                    f"(pid {holder_pid}: {holder_label}).\n"
                    f"   Wait for it to finish, or pass --force / set "
                    f"FORCE_TEST_RUN=1 to run anyway.",
                    file=sys.stderr,
                )
                return False
            time.sleep(TEST_LOCK_POLL_INTERVAL_S)
            continue

        # Holder PID is dead (or the file was unreadable/malformed) — a
        # stale lock left behind by a crashed run. Remove it and retry the
        # atomic create; best-effort, another process may win the race to
        # remove/recreate it first, which is fine, the loop just retries.
        with contextlib.suppress(OSError):
            os.remove(lock_path)


def _release_test_lock(lock_path):
    """Remove the lock file created by _acquire_test_lock, if present.

    Args:
        lock_path: Path to the lock file to remove.
    """
    with contextlib.suppress(OSError):
        os.remove(lock_path)


def get_venv_bin(name):
    """Get the path to a binary in the virtual environment if it exists, otherwise return the name."""
    venv_dir = Path("venv")
    if sys.platform == "win32":
        bin_path = venv_dir / "Scripts" / f"{name}.exe"
    else:
        bin_path = venv_dir / "bin" / name

    if bin_path.exists():
        return str(bin_path)
    return name


def _build_memory_limit_preexec_fn():
    """Build a preexec_fn that caps the pytest subprocess's virtual memory.

    Returns None on Windows (RLIMIT_AS/setrlimit aren't available there —
    see the module-level comment below for what to do instead on that
    platform) or if disabled via BACKEND_TEST_MEM_LIMIT_MB=0.

    Returns:
        A zero-arg callable suitable for subprocess.run's preexec_fn, or
        None.

    Note:
        Defends against exactly the failure mode that motivated this: a
        single pytest process's virtual memory growing from ~14 GB to
        ~58 GB over a full sequential run (hundreds of tests each
        creating and disposing a fresh SQLAlchemy Engine/QueuePool against
        real Postgres — glibc malloc doesn't reliably return freed arenas
        to the OS), eventually triggering the kernel OOM killer for the
        whole machine rather than just this process. pytest-xdist (see
        the -n handling below) is the main fix — splitting the run across
        several shorter-lived worker processes means each one only
        accumulates a fraction of the create/dispose cycles — but this is
        a second, independent safety net: even a single worker that
        somehow still leaks gets killed cleanly with a plain allocation
        failure once it crosses the cap, instead of being allowed to grow
        unbounded and threaten the rest of the system. RLIMIT_AS bounds
        *virtual* address space specifically, which is the metric that
        was actually growing unbounded here (RSS stayed around ~5 GB the
        whole time) — so this catches the leak pattern directly rather
        than a proxy for it.

        Applied via preexec_fn on the top-level pytest subprocess call;
        POSIX rlimits are inherited across fork(), so pytest-xdist worker
        subprocesses (forked from that same process) inherit the same
        per-worker cap automatically — one setrlimit call covers all of
        them. Sized at DEFAULT_MEM_LIMIT_MB (8 GiB) per *process*, not
        for the whole worker fleet combined: normal per-worker usage
        under xdist is a small fraction of that (the original 58 GB leak
        divided across N workers, each handling ~1/N of the create/
        dispose cycles), so this is comfortably above any legitimate
        single-worker run and only fires on a genuine runaway process.
    """
    if sys.platform == "win32":
        return None

    limit_mb = int(os.environ.get("BACKEND_TEST_MEM_LIMIT_MB", DEFAULT_MEM_LIMIT_MB))
    if limit_mb <= 0:
        return None

    import resource

    limit_bytes = limit_mb * 1024 * 1024

    def _set_limit():
        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))

    return _set_limit


def main():
    # Ensure we are in Backend directory
    backend_dir = Path(__file__).parent.parent
    os.chdir(backend_dir)

    # Parse args. Coverage now defaults OFF: local/agent runs (no flags, or
    # --quick, which is accepted as a no-op for backward compatibility) skip
    # coverage tracing, which holds extra data in memory for the entire run
    # on top of everything else. CI/anyone who explicitly wants a coverage
    # report passes --coverage (or --full, an alias) to opt in.
    coverage = "--coverage" in sys.argv or "--full" in sys.argv
    verbose = "--verbose" in sys.argv
    no_parallel = "--no-parallel" in sys.argv
    force = "--force" in sys.argv or os.environ.get("FORCE_TEST_RUN") == "1"

    test_file = None
    if "--test" in sys.argv:
        try:
            idx = sys.argv.index("--test")
            test_file = sys.argv[idx + 1]
        except (ValueError, IndexError):
            pass

    workers = os.environ.get("BACKEND_TEST_WORKERS") or _default_worker_count()

    # Ensure virtualenv binaries are located if present
    pytest_bin = get_venv_bin("pytest")

    # Set env variables. Uses setdefault (not direct assignment) for the
    # test-identity/DB vars so a caller that already configured a real
    # target DB (e.g. the CI "Integration Tests" job, which provisions a
    # real Postgres service, runs migrations against it, and starts the
    # backend against it) isn't silently overridden back onto the SQLite
    # in-memory default meant for fast, isolated local runs.
    env = os.environ.copy()
    env["PYTHONPATH"] = str(backend_dir) + (os.pathsep + env.get("PYTHONPATH", "") if env.get("PYTHONPATH") else "")
    env.setdefault("FLASK_ENV", "testing")
    env.setdefault("SECRET_KEY", "test-secret-key-for-local-testing")
    env.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-for-local-testing")
    env.setdefault("DATABASE_URL", "sqlite:///:memory:")

    # Build command
    cmd = [pytest_bin]
    if test_file:
        cmd.append(test_file)
    else:
        cmd.append("app/")

    if verbose:
        cmd.extend(["-v", "-s"])
    else:
        cmd.append("-v")

    if coverage:
        cmd.extend(["--cov=app", "--cov-report=term", "--cov-report=xml", "--cov-report=html"])

    # pytest-xdist: run every test in its own worker process rather than
    # accumulating hundreds of tests' worth of Engine/QueuePool churn inside
    # one long-lived process (see _build_memory_limit_preexec_fn's docstring
    # for the full story). app/conftest.py's `app` fixture and
    # draw_service_test.py's own override of it are both pytest-xdist-aware
    # (each worker gets its own Postgres schema, so parallel workers can't
    # race on shared-table DDL or step on each other's rows) — this is only
    # safe to enable because of that, not a generic "add -n auto" change.
    # The worker count itself is RAM-aware, not cpu_count()-based — see
    # _default_worker_count's docstring for why plain "auto" destabilized
    # this machine's WSL2 VM despite never triggering the kernel OOM
    # killer. Override with BACKEND_TEST_WORKERS (an integer, or "auto" to
    # opt back into cpu_count()-based scaling), or pass --no-parallel to
    # disable xdist entirely (single process, exactly the pre-xdist
    # behavior).
    if not no_parallel:
        cmd.extend(["-n", workers])

    preexec_fn = _build_memory_limit_preexec_fn()
    # BACKEND_TEST_MEM_LIMIT_MB=0 (or Windows, where this is always None)
    # disables the cap — see _build_memory_limit_preexec_fn's docstring.
    # On Windows there's no equivalent of RLIMIT_AS via the stdlib; use Job
    # Objects (e.g. via the pywin32 or psutil packages) if this is ever
    # needed there, or rely on pytest-xdist's process-splitting alone.
    #
    # Local-machine defense in depth, separate from this cap: consider
    # installing `earlyoom` (or enabling `systemd-oomd`, on distros that
    # ship it) in the WSL2 distro. The kernel's own OOM killer only steps
    # in once the system is already critically low on memory and picks a
    # victim by a fairly coarse heuristic (can take down an unrelated
    # process, or the VM's init); earlyoom polls available memory/swap and
    # intervenes earlier and more predictably. Complementary to, not a
    # replacement for, the per-process RLIMIT_AS cap above: that stops one
    # leaking pytest worker from becoming a problem in the first place,
    # earlyoom is the last line of defense if something else on the
    # machine (or a test running without this script, or a future
    # regression) still runs the system out of memory.
    # Cross-suite lock: a full backend run (this script) and a full
    # frontend run (App/Frontend/scripts/with-test-lock.cjs) are each
    # RAM-heavy on their own (see _default_worker_count's docstring above)
    # — running both at once is what actually destabilized the WSL2 VM
    # this whole module was built to prevent. Skipped for --no-parallel
    # (a single-process run isn't the "heavy" case this guards against),
    # in CI (frontend/backend jobs already run in separate runners/
    # containers there, so nothing to contend with), and via --force/
    # FORCE_TEST_RUN=1 for a deliberate concurrent run. See
    # _acquire_test_lock's docstring for why this hand-rolled protocol
    # rather than the `filelock` package.
    lock_path = backend_dir.parent.parent / TEST_LOCK_FILENAME
    lock_held = False
    if not no_parallel and not force and not os.environ.get("CI"):
        lock_held = _acquire_test_lock(lock_path, f"backend pytest, {workers} workers")
        if not lock_held:
            sys.exit(1)
        atexit.register(_release_test_lock, lock_path)

    print(f"Running: {' '.join(cmd)}")
    try:
        res = subprocess.run(cmd, env=env, shell=(sys.platform == 'win32'), preexec_fn=preexec_fn)
    finally:
        if lock_held:
            _release_test_lock(lock_path)
    sys.exit(res.returncode)

if __name__ == '__main__':
    main()
