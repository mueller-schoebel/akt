/**
 * sessionBootstrap tests: startup restore and legacy localStorage cleanup (#996).
 */

import { describe, it, expect } from 'vitest'
import { waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { getAuthSession, setLogoutFailed } from '../authSession'
import { initSession } from './sessionBootstrap'

const REFRESH_URL = '*/api/public/customer-portal/account/session/refresh'
const LOGOUT_URL = '*/api/public/customer-portal/account/session/logout'
const LEGACY_LOGOUT_URL = '*/api/public/customer-portal/account/logout'

/** Sets the JS-readable CSRF cookie the backend sets at login. */
function setCsrfCookie() {
  document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
}

describe('initSession', () => {
  it('restores the session from the cookie, sending the CSRF header', async () => {
    setCsrfCookie()
    let csrfHeader: string | null = null
    server.use(
      http.post(REFRESH_URL, ({ request }) => {
        csrfHeader = request.headers.get('X-CSRF-TOKEN')
        return HttpResponse.json({
          access_token: 'restored',
          account: { email: 'ada@example.com' },
        })
      })
    )

    const done = initSession()
    expect(getAuthSession().restoring).toBe(true)
    await done

    expect(csrfHeader).toBe('csrf-1')
    expect(getAuthSession()).toMatchObject({
      accessToken: 'restored',
      email: 'ada@example.com',
      restoring: false,
    })
  })

  it('stays a guest when the server rejects the cookie', async () => {
    setCsrfCookie()
    server.use(
      http.post(REFRESH_URL, () =>
        HttpResponse.json({ error_code: 'auth.token_invalid' }, { status: 401 })
      )
    )

    await initSession()

    expect(getAuthSession()).toMatchObject({ accessToken: null, restoring: false })
  })

  it('keeps the cookie and stays a guest when offline at startup', async () => {
    setCsrfCookie()
    server.use(http.post(REFRESH_URL, () => HttpResponse.error()))

    await initSession()

    expect(getAuthSession()).toMatchObject({ accessToken: null, restoring: false })
    expect(document.cookie).toContain('customer_csrf_refresh_token=csrf-1')
  })

  it('sends no request and does not restore without the CSRF cookie', async () => {
    // onUnhandledRequest: 'error' fails the test on any request.
    const done = initSession()
    expect(getAuthSession().restoring).toBe(false)
    await done
    expect(getAuthSession().accessToken).toBeNull()
  })

  it('removes legacy keys and revokes that session via the legacy logout, without restoring', async () => {
    localStorage.setItem('customer-pwa:auth-token', 'legacy-access')
    localStorage.setItem('customer-pwa:account-email', 'ada@example.com')
    localStorage.setItem('customer-pwa:refresh-token', 'legacy-refresh')
    localStorage.setItem('customer-pwa:watched-numbers:test-org:2026', '[7]')
    let legacyAuth: string | null = null
    let legacyBody: unknown = null
    server.use(
      http.post(LEGACY_LOGOUT_URL, async ({ request }) => {
        legacyAuth = request.headers.get('Authorization')
        legacyBody = await request.json()
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    await initSession()

    expect(localStorage.getItem('customer-pwa:auth-token')).toBeNull()
    expect(localStorage.getItem('customer-pwa:account-email')).toBeNull()
    expect(localStorage.getItem('customer-pwa:refresh-token')).toBeNull()
    // Guest data stays untouched.
    expect(localStorage.getItem('customer-pwa:watched-numbers:test-org:2026')).toBe('[7]')
    expect(legacyAuth).toBe('Bearer legacy-access')
    expect(legacyBody).toEqual({ refresh_token: 'legacy-refresh' })
    expect(getAuthSession()).toMatchObject({ accessToken: null, restoring: false })
  })

  it('retries the legacy logout once on a network failure, then revokes a remaining cookie', async () => {
    localStorage.setItem('customer-pwa:auth-token', 'legacy-access')
    setCsrfCookie()
    let legacyCalls = 0
    let sessionLogoutCsrf: string | null = null
    let refreshCalls = 0
    server.use(
      http.post(LEGACY_LOGOUT_URL, () => {
        legacyCalls += 1
        return HttpResponse.error()
      }),
      http.post(LOGOUT_URL, ({ request }) => {
        sessionLogoutCsrf = request.headers.get('X-CSRF-TOKEN')
        return HttpResponse.json({ message: 'Logout successful' })
      }),
      http.post(REFRESH_URL, () => {
        refreshCalls += 1
        return HttpResponse.json({ access_token: 'x', account: { email: 'a@example.com' } })
      })
    )

    await initSession()

    expect(legacyCalls).toBe(2)
    expect(sessionLogoutCsrf).toBe('csrf-1')
    expect(refreshCalls).toBe(0)
  })

  it('after a failed logout, going online retries the logout and never restores', async () => {
    setCsrfCookie()
    setLogoutFailed(true)
    let refreshCalls = 0
    let logoutCalls = 0
    server.use(
      http.post(REFRESH_URL, () => {
        refreshCalls += 1
        return HttpResponse.json({ access_token: 'x', account: { email: 'a@example.com' } })
      }),
      http.post(LOGOUT_URL, () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    await initSession()
    expect(refreshCalls).toBe(0)

    window.dispatchEvent(new Event('online'))

    await waitFor(() => expect(getAuthSession().logoutFailed).toBe(false))
    expect(logoutCalls).toBe(1)
    expect(refreshCalls).toBe(0)
  })

  it('runs only once (StrictMode double call)', async () => {
    setCsrfCookie()
    let refreshCalls = 0
    server.use(
      http.post(REFRESH_URL, () => {
        refreshCalls += 1
        return HttpResponse.json({ access_token: 'restored', account: { email: 'a@example.com' } })
      })
    )

    await Promise.all([initSession(), initSession()])

    expect(refreshCalls).toBe(1)
  })
})
