import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { resetSession, seedRefreshSession } from '@/tests/sessionHelpers'
import { getAccessToken, setAccessToken } from '@shared/services/auth/tokenStoreService'
import { getRefreshCsrfToken } from '@shared/services/auth/csrfTokenService'
import { isSessionDead, refreshAccessToken } from './tokenRefresh'

const BASE = window.location.origin

/**
 * Settles a refresh while fake time runs, so the up-to-1 s cookie wait costs no real time.
 * @param {Promise<T>} promise - The pending refresh.
 * @returns {Promise<T | unknown>} Its result, or the error it failed with.
 */
async function settleWithFakeTime<T>(promise: Promise<T>): Promise<T | unknown> {
  const settled = promise.catch((error: unknown) => error)
  for (let step = 0; step < 60; step += 1) {
    await vi.advanceTimersByTimeAsync(50)
  }
  return settled
}

/**
 * Sets the CSRF cookie to a value unique to the test. The module remembers a rejected cookie
 * across calls (#862), so tests ending in "not settled" must not share the default `test-csrf`.
 * @param {string} value - The cookie value.
 */
function setCsrfCookie(value: string): void {
  document.cookie = `csrf_refresh_token=${value}; path=/`
}

describe('refreshAccessToken', () => {
  beforeEach(() => {
    resetSession()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    resetSession()
  })

  it('rejects without a request when there is no CSRF cookie (no session)', async () => {
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json({ access_token: 'x' })
      })
    )

    await expect(refreshAccessToken(BASE)).rejects.toThrow('No session to refresh')
    expect(calls).toBe(0)
  })

  it('runs the refresh inside the cross-tab Web Lock when navigator.locks exists', async () => {
    seedRefreshSession()
    const request = vi.fn(async (_name: string, task: () => Promise<string>) => task())
    vi.stubGlobal('navigator', { ...navigator, locks: { request } })
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'locked-token' }))
    )

    const token = await refreshAccessToken(BASE)

    expect(request).toHaveBeenCalledTimes(1)
    expect(request).toHaveBeenCalledWith('advent-auth-refresh', expect.any(Function))
    expect(token).toBe('locked-token')
    expect(getAccessToken()).toBe('locked-token')
  })

  it('shares one request between concurrent callers', async () => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json({ access_token: 'shared' })
      })
    )

    const [a, b] = await Promise.all([refreshAccessToken(BASE), refreshAccessToken(BASE)])

    expect(a).toBe('shared')
    expect(b).toBe('shared')
    expect(calls).toBe(1)
  })

  it.each(['auth.token_revoked', 'auth.csrf_invalid'])(
    'retries once with the rotated cookie when another tab rotated it (401 %s)',
    async (errorCode) => {
      seedRefreshSession()
      const seenCsrf: Array<string | null> = []
      server.use(
        http.post('*/api/auth/refresh', ({ request }) => {
          seenCsrf.push(request.headers.get('X-CSRF-TOKEN'))
          if (seenCsrf.length === 1) {
            // Another tab rotated the cookies while this request was in flight.
            document.cookie = 'csrf_refresh_token=rotated-csrf; path=/'
            return HttpResponse.json({ error_code: errorCode }, { status: 401 })
          }
          return HttpResponse.json({ access_token: 'after-retry' })
        })
      )

      await expect(refreshAccessToken(BASE)).resolves.toBe('after-retry')
      expect(seenCsrf).toEqual(['test-csrf', 'rotated-csrf'])
    }
  )

  it('waits briefly for a rotation still in flight in another tab, then retries with its cookie', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    seedRefreshSession()
    const seenCsrf: Array<string | null> = []
    server.use(
      http.post('*/api/auth/refresh', ({ request }) => {
        seenCsrf.push(request.headers.get('X-CSRF-TOKEN'))
        if (seenCsrf.length === 1) {
          // The winner tab's Set-Cookie lands only after our 401 (no Web Locks).
          setTimeout(() => setCsrfCookie('rotated-late'), 200)
          return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
        }
        return HttpResponse.json({ access_token: 'after-wait' })
      })
    )

    await expect(settleWithFakeTime(refreshAccessToken(BASE))).resolves.toBe('after-wait')
    expect(seenCsrf).toEqual(['test-csrf', 'rotated-late'])
  })

  it('treats a token_revoked 401 with a kept, unchanged cookie as not settled and never re-sends that cookie', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    setCsrfCookie('unsettled-1')
    const seenCsrf: Array<string | null> = []
    server.use(
      http.post('*/api/auth/refresh', ({ request }) => {
        seenCsrf.push(request.headers.get('X-CSRF-TOKEN'))
        return seenCsrf.length === 1
          ? HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
          : HttpResponse.json({ access_token: 'after-rotation' })
      })
    )

    const error = await settleWithFakeTime(refreshAccessToken(BASE))
    expect((error as Error).name).toBe('RefreshNotSettledError')
    expect(isSessionDead(error)).toBe(false)

    // A later refresh with the same, already rejected cookie fails at once, without a request.
    const again = await settleWithFakeTime(refreshAccessToken(BASE))
    expect((again as Error).name).toBe('RefreshNotSettledError')
    expect(seenCsrf).toEqual(['unsettled-1'])

    // Once the rotated cookie arrives, refreshing works again.
    setCsrfCookie('unsettled-1-rotated')
    await expect(refreshAccessToken(BASE)).resolves.toBe('after-rotation')
    expect(seenCsrf).toEqual(['unsettled-1', 'unsettled-1-rotated'])
  })

  it('stops waiting at the wall-clock deadline even if the poll timers are throttled', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    setCsrfCookie('throttled-1')
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    const settled = refreshAccessToken(BASE).catch((e: unknown) => e)
    // Let the 401 arrive (and the wait start) before the clock jumps.
    await vi.waitFor(() => expect(calls).toBe(1))
    await vi.advanceTimersByTimeAsync(0)
    // A background tab: the clock jumps 5 s while only one poll timer fires.
    vi.setSystemTime(Date.now() + 5000)
    await vi.advanceTimersByTimeAsync(100)

    expect(((await Promise.race([settled, Promise.resolve('pending')])) as Error).name).toBe(
      'RefreshNotSettledError'
    )
    expect(calls).toBe(1)
  })

  it('ends the session locally, without a request, once a rejected cookie stayed unchanged past the grace window', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    setCsrfCookie('stale-1')
    setAccessToken('old-access')
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    const first = await settleWithFakeTime(refreshAccessToken(BASE))
    expect((first as Error).name).toBe('RefreshNotSettledError')

    // The rotation never reached this browser (lost response): 10 s grace + 5 s buffer passed.
    vi.setSystemTime(Date.now() + 16_000)
    const second = await settleWithFakeTime(refreshAccessToken(BASE))

    expect(isSessionDead(second)).toBe(true)
    expect(calls).toBe(1)
    // Nothing left that could POST /logout (or re-send the cookie after a reload).
    expect(getRefreshCsrfToken()).toBeNull()
    expect(getAccessToken()).toBeNull()
  })

  it('declares the session dead when the cookie is deleted while waiting for a rotation', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        setTimeout(() => {
          document.cookie = 'csrf_refresh_token=; path=/; max-age=0'
        }, 100)
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    const error = await settleWithFakeTime(refreshAccessToken(BASE))

    expect(error).toMatchObject({ response: { status: 401 } })
    expect(isSessionDead(error)).toBe(true)
    expect(calls).toBe(1)
  })

  it('shares one refresh, including the wait for a rotated cookie, between concurrent callers', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        if (calls === 1) {
          setTimeout(() => setCsrfCookie('rotated-late'), 100)
          return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
        }
        return HttpResponse.json({ access_token: 'shared-after-wait' })
      })
    )

    const results = await settleWithFakeTime(
      Promise.all([refreshAccessToken(BASE), refreshAccessToken(BASE), refreshAccessToken(BASE)])
    )

    expect(results).toEqual(['shared-after-wait', 'shared-after-wait', 'shared-after-wait'])
    expect(calls).toBe(2)
  })

  it('sends a failed retry through the same decision: token_revoked with the cookie kept is not settled', async () => {
    setCsrfCookie('retry-1')
    const seenCsrf: Array<string | null> = []
    server.use(
      http.post('*/api/auth/refresh', ({ request }) => {
        seenCsrf.push(request.headers.get('X-CSRF-TOKEN'))
        if (seenCsrf.length === 1) setCsrfCookie('retry-2')
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    const error = await refreshAccessToken(BASE).catch((e: unknown) => e)

    expect((error as Error).name).toBe('RefreshNotSettledError')
    expect(isSessionDead(error)).toBe(false)
    expect(seenCsrf).toEqual(['retry-1', 'retry-2'])
  })

  it('declares the session dead when the retry finds the cookies deleted', async () => {
    setCsrfCookie('retry-dead-1')
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        document.cookie =
          calls === 1
            ? 'csrf_refresh_token=retry-dead-2; path=/'
            : 'csrf_refresh_token=; path=/; max-age=0'
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    const error = await refreshAccessToken(BASE).catch((e: unknown) => e)

    expect(isSessionDead(error)).toBe(true)
    expect(calls).toBe(2)
  })

  it('gives up after a single retry when the 401 persists, even if the cookie keeps changing', async () => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        document.cookie = `csrf_refresh_token=rotated-${calls}; path=/`
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    // Hard limit: one retry. The cookie changed again, so the session is not dead either.
    const error = await refreshAccessToken(BASE).catch((e: unknown) => e)
    expect((error as Error).name).toBe('RefreshNotSettledError')
    expect(calls).toBe(2)
  })

  // #862: re-presenting the token the server just rejected can land after the reuse grace
  // window and revoke the whole session family, so an unchanged cookie is never retried.
  it('does not re-present the same cookie after a csrf_invalid 401 and declares the session dead', async () => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json({ error_code: 'auth.csrf_invalid' }, { status: 401 })
      })
    )

    const error = await refreshAccessToken(BASE).catch((e: unknown) => e)

    expect(error).toMatchObject({ response: { status: 401 } })
    expect(isSessionDead(error)).toBe(true)
    expect(calls).toBe(1)
  })

  it('keeps the session on a 429 and does not retry by itself', async () => {
    setAccessToken('current')
    setCsrfCookie('rate-limited')
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json(
          { error: 'Too many attempts', error_code: 'auth.rate_limited' },
          { status: 429 }
        )
      })
    )

    const error = await refreshAccessToken(BASE).catch((e: unknown) => e)
    expect(error).toMatchObject({ response: { status: 429 } })
    expect(isSessionDead(error)).toBe(false)
    expect(calls).toBe(1)
    expect(getAccessToken()).toBe('current')
    expect(getRefreshCsrfToken()).toBe('rate-limited')

    // The cookie is not remembered as rejected: the next refresh sends it again and succeeds.
    server.use(http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'fresh' })))
    await expect(refreshAccessToken(BASE)).resolves.toBe('fresh')
  })

  it('does not retry when the server deleted the cookies (family revoked / dead session)', async () => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        document.cookie = 'csrf_refresh_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT'
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    await expect(refreshAccessToken(BASE)).rejects.toMatchObject({ response: { status: 401 } })
    expect(calls).toBe(1)
  })

  it.each([
    'auth.token_invalid',
    'auth.token_missing',
    'auth.user_not_found_or_inactive',
    undefined,
  ])('does not retry a 401 with error code %s, even if the cookie changed', async (errorCode) => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        document.cookie = 'csrf_refresh_token=rotated-csrf; path=/'
        return HttpResponse.json(errorCode ? { error_code: errorCode } : {}, { status: 401 })
      })
    )

    await expect(refreshAccessToken(BASE)).rejects.toMatchObject({ response: { status: 401 } })
    expect(calls).toBe(1)
  })

  it('does not retry on a network error (the rotation response may be lost)', async () => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.error()
      })
    )

    await expect(refreshAccessToken(BASE)).rejects.toThrow()
    expect(calls).toBe(1)
  })

  it('does not retry when the session reached its absolute lifetime (auth.session_expired)', async () => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json({ error_code: 'auth.session_expired' }, { status: 401 })
      })
    )

    await expect(refreshAccessToken(BASE)).rejects.toMatchObject({ response: { status: 401 } })
    expect(calls).toBe(1)
  })

  it('does not retry on non-401 failures', async () => {
    seedRefreshSession()
    let calls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        calls += 1
        return HttpResponse.json({ error: 'boom' }, { status: 500 })
      })
    )

    await expect(refreshAccessToken(BASE)).rejects.toMatchObject({ response: { status: 500 } })
    expect(calls).toBe(1)
  })
})
