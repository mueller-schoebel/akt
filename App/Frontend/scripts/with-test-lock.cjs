#!/usr/bin/env node
/**
 * Cross-suite heavy-test-run lock wrapper.
 *
 * Wraps a heavy frontend test command (vitest run / vitest run --coverage)
 * so it doesn't run at the same time as a heavy backend pytest run
 * (App/Backend/scripts/run_tests.py) — both are RAM-heavy on their own,
 * and running both at once is what destabilized the WSL2 VM this exists
 * to prevent (2026-08-18).
 *
 * Shares a lock file (repo root, .test-run.lock) with run_tests.py, using
 * the identical hand-rolled protocol implemented there (see that file's
 * _acquire_test_lock docstring for why: Python's `filelock` and Node's
 * `proper-lockfile` use different, non-interoperable locking primitives,
 * so a real OS-level or npm-library lock wouldn't reliably work across
 * both languages on the same file — atomically creating a file that
 * doesn't yet exist is a primitive both languages share instead).
 *
 * Usage: node scripts/with-test-lock.cjs <command> [args...]
 *   e.g. node scripts/with-test-lock.cjs vitest run --coverage
 *
 * Skips the lock entirely (runs the wrapped command directly) when:
 *   - CI is set (frontend/backend CI jobs already run in separate
 *     runners/containers, nothing to contend with)
 *   - --force is passed to this wrapper, or FORCE_TEST_RUN=1 is set
 */
const { spawnSync } = require('child_process')
const fs = require('fs')
const path = require('path')

const LOCK_FILENAME = '.test-run.lock'
const LOCK_TIMEOUT_MS = 5000
const LOCK_POLL_INTERVAL_MS = 500

function sleepSync(ms) {
  // Node has no plain synchronous sleep; Atomics.wait on a throwaway
  // SharedArrayBuffer is the standard way to block the event loop for a
  // fixed duration without spinning the CPU in a busy-wait loop.
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms)
}

function isPidAlive(pid) {
  try {
    // Signal 0 sends nothing but still validates the pid exists — Node
    // implements this correctly cross-platform (POSIX and Windows both),
    // unlike raw OS signal semantics.
    process.kill(pid, 0)
    return true
  } catch (err) {
    return err.code === 'EPERM' // exists, just owned by someone else
  }
}

function acquireLock(lockPath, label) {
  const deadline = Date.now() + LOCK_TIMEOUT_MS
  for (;;) {
    try {
      const fd = fs.openSync(lockPath, 'wx') // O_CREAT | O_EXCL | O_WRONLY
      fs.writeSync(fd, `${process.pid}\n${label}\n`)
      fs.closeSync(fd)
      return true
    } catch (err) {
      if (err.code !== 'EEXIST') throw err
    }

    let holderPid = null
    let holderLabel = 'unknown'
    try {
      const [pidLine, labelLine] = fs.readFileSync(lockPath, 'utf8').split('\n')
      holderPid = parseInt(pidLine, 10)
      if (labelLine) holderLabel = labelLine
    } catch {
      // Lock file vanished or is malformed — treated as stale below.
    }

    if (holderPid && !Number.isNaN(holderPid) && isPidAlive(holderPid)) {
      if (Date.now() >= deadline) {
        process.stderr.write(
          `⚠️  Another heavy test run is already in progress ` +
            `(pid ${holderPid}: ${holderLabel}).\n` +
            `   Wait for it to finish, or pass --force / set FORCE_TEST_RUN=1 to run anyway.\n`
        )
        return false
      }
      sleepSync(LOCK_POLL_INTERVAL_MS)
      continue
    }

    // Stale lock (dead holder, or unreadable/malformed file) — remove and
    // retry the atomic create. Best-effort: another process may win the
    // race to remove/recreate it first, which is fine, the loop retries.
    try {
      fs.unlinkSync(lockPath)
    } catch {
      // ignore
    }
  }
}

function releaseLock(lockPath) {
  try {
    fs.unlinkSync(lockPath)
  } catch {
    // ignore
  }
}

function main() {
  const args = process.argv.slice(2)
  const forceIdx = args.indexOf('--force')
  const force = forceIdx !== -1 || process.env.FORCE_TEST_RUN === '1'
  if (forceIdx !== -1) args.splice(forceIdx, 1)

  if (args.length === 0) {
    process.stderr.write('Usage: with-test-lock.cjs <command> [args...]\n')
    process.exit(2)
  }

  const skipLock = Boolean(process.env.CI) || force
  const lockPath = path.resolve(__dirname, '..', '..', '..', LOCK_FILENAME)

  let lockHeld = false
  if (!skipLock) {
    lockHeld = acquireLock(lockPath, `frontend vitest: ${args.join(' ')}`)
    if (!lockHeld) {
      process.exit(1)
    }
  }

  let status = 1
  try {
    const res = spawnSync(args[0], args.slice(1), { stdio: 'inherit', shell: true })
    status = res.status === null ? 1 : res.status
  } finally {
    if (lockHeld) releaseLock(lockPath)
  }
  process.exit(status)
}

main()
