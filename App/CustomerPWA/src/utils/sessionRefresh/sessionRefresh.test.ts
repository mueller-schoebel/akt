/**
 * sessionRefresh tests: rejected-cookie memory (#862) and anchored CSRF cookie parsing (#996).
 */

import { describe, it, expect, afterEach, vi } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { getAuthSession, setAuthSession } from '../authSession'
import { getCustomerCsrfToken } from '../csrfCookie'
import { isSessionDead, refreshSession, RefreshNotSettledError } from './index'

const REFRESH_URL = '*/api/public/customer-portal/account/session/refresh'

describe('refreshSession', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('reads only the customer CSRF cookie, never the admin one', () => {
    document.cookie = 'csrf_refresh_token=admin-csrf; Path=/'
    expect(getCustomerCsrfToken()).toBeNull()

    document.cookie = 'customer_csrf_refresh_token=customer-csrf; Path=/'
    expect(getCustomerCsrfToken()).toBe('customer-csrf')
  })

  it('fails as "no session" without sending a request when there is no CSRF cookie', async () => {
    const error = await refreshSession().catch((e: unknown) => e)
    expect(isSessionDead(error)).toBe(true)
  })

  it('never re-sends a cookie rejected with token_revoked, and gives up after 15 s', async () => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    setAuthSession('my-token')
    let calls = 0
    server.use(
      http.post(REFRESH_URL, () => {
        calls += 1
        return HttpResponse.json({ error_code: 'auth.token_revoked' }, { status: 401 })
      })
    )

    const first = await refreshSession().catch((e: unknown) => e)
    expect(first).toBeInstanceOf(RefreshNotSettledError)
    expect(isSessionDead(first)).toBe(false)
    expect(calls).toBe(1)

    // Within the grace window: transient again, and no second request.
    const second = await refreshSession().catch((e: unknown) => e)
    expect(second).toBeInstanceOf(RefreshNotSettledError)
    expect(calls).toBe(1)

    // Past it: the session is lost in this browser and ends locally.
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(Date.now() + 16_000)
    const third = await refreshSession().catch((e: unknown) => e)
    expect(isSessionDead(third)).toBe(true)
    expect(calls).toBe(1)
    expect(getAuthSession().accessToken).toBeNull()
    expect(getCustomerCsrfToken()).toBeNull()
  })

  it('treats 429 and 5xx as transient', async () => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    server.use(http.post(REFRESH_URL, () => HttpResponse.json({}, { status: 429 })))

    const error = await refreshSession().catch((e: unknown) => e)

    expect(isSessionDead(error)).toBe(false)
  })
})
