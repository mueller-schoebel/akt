/**
 * Cross-tab Web Lock for every request that presents the refresh cookie (#996).
 *
 * The cookie is shared by all tabs and rotated on every refresh, so refresh and
 * logout must not overlap: a logout that read the CSRF cookie just before
 * another tab rotated it would present a stale cookie. The name differs from
 * the admin app's (`advent-auth-refresh`), so the two apps never block each other.
 */

export const SESSION_LOCK_NAME = 'customer-pwa-auth-refresh'
/** Give up waiting for the lock after this long (a hung holder must not block forever). */
const LOCK_WAIT_TIMEOUT_MS = 15_000

/**
 * Runs `task` exclusively across the tabs of this origin when the Web Locks API
 * exists, otherwise just runs it.
 * @param task - The work to run while holding the lock.
 * @returns The task's result.
 * @throws {DOMException} `TimeoutError`/`AbortError` if the lock was not granted in time.
 */
export async function withSessionLock<T>(task: () => Promise<T>): Promise<T> {
  const locks = typeof navigator === 'undefined' ? undefined : navigator.locks
  if (!locks) return task()
  return locks.request(
    SESSION_LOCK_NAME,
    { signal: AbortSignal.timeout(LOCK_WAIT_TIMEOUT_MS) },
    task
  )
}
