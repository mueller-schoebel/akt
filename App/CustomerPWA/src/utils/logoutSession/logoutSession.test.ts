/**
 * logoutSession tests: server revoke via `/session/logout`, local clear (#996).
 */

import { describe, it, expect, vi } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { getAuthSession, setAuthSession } from '../authSession'
import { refreshSession } from '../sessionRefresh'
import { logoutSession } from './logoutSession'

const LOGOUT_URL = '*/api/public/customer-portal/account/session/logout'
const REFRESH_URL = '*/api/public/customer-portal/account/session/refresh'

describe('logoutSession', () => {
  it('sends the Bearer token and CSRF header, and clears the session', async () => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    setAuthSession('my-token', 'ada@example.com')
    let headers: Headers | null = null
    server.use(
      http.post(LOGOUT_URL, ({ request }) => {
        headers = request.headers
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    const ok = await logoutSession()

    expect(ok).toBe(true)
    expect(headers!.get('Authorization')).toBe('Bearer my-token')
    expect(headers!.get('X-CSRF-TOKEN')).toBe('csrf-1')
    expect(getAuthSession()).toMatchObject({ accessToken: null, email: null, logoutFailed: false })
  })

  it('logs out locally and flags the hint when the server is unreachable', async () => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    setAuthSession('my-token')
    server.use(http.post(LOGOUT_URL, () => HttpResponse.error()))

    const ok = await logoutSession()

    expect(ok).toBe(false)
    expect(getAuthSession()).toMatchObject({ accessToken: null, logoutFailed: true })
  })

  it('treats a 401 (nothing left to revoke) as done', async () => {
    setAuthSession('my-token')
    server.use(
      http.post(LOGOUT_URL, () =>
        HttpResponse.json({ error_code: 'auth.token_missing' }, { status: 401 })
      )
    )

    expect(await logoutSession()).toBe(true)
    expect(getAuthSession().logoutFailed).toBe(false)
  })

  it('a refresh still in flight cannot log the user back in', async () => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    setAuthSession('my-token')
    let releaseRefresh: () => void = () => {}
    server.use(
      http.post(REFRESH_URL, async () => {
        await new Promise<void>((resolve) => (releaseRefresh = resolve))
        return HttpResponse.json({ access_token: 'late', account: { email: 'a@example.com' } })
      }),
      http.post(LOGOUT_URL, () => HttpResponse.json({ message: 'Logout successful' }))
    )

    const refresh = refreshSession().catch(() => null)
    await new Promise((resolve) => setTimeout(resolve, 10))
    await logoutSession()
    releaseRefresh()
    await refresh

    expect(getAuthSession().accessToken).toBeNull()
  })

  it('retries once with the rotated cookie when the first logout hit a stale one', async () => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    setAuthSession('my-token')
    const sentCsrf: Array<string | null> = []
    server.use(
      http.post(LOGOUT_URL, ({ request }) => {
        sentCsrf.push(request.headers.get('X-CSRF-TOKEN'))
        if (sentCsrf.length === 1) {
          // Another tab rotated the cookie while this request was on its way.
          document.cookie = 'customer_csrf_refresh_token=csrf-2; Path=/'
          return HttpResponse.json({ error_code: 'auth.csrf_invalid' }, { status: 401 })
        }
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    expect(await logoutSession()).toBe(true)
    expect(sentCsrf).toEqual(['csrf-1', 'csrf-2'])
  })

  it('removes the push subscription before clearing, refreshing an expired token on the way', async () => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    setAuthSession('old-token')
    const unsubscribeAuth: Array<string | null> = []
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: {
        getRegistration: vi.fn().mockResolvedValue({
          pushManager: {
            getSubscription: vi.fn().mockResolvedValue({
              endpoint: 'https://push.example.com/abc',
              unsubscribe: vi.fn().mockResolvedValue(true),
            }),
          },
        }),
      },
    })
    let logoutAuth: string | null = null
    server.use(
      http.post('*/api/public/customer-portal/account/push/unsubscribe', ({ request }) => {
        const auth = request.headers.get('Authorization')
        unsubscribeAuth.push(auth)
        return auth === 'Bearer old-token'
          ? HttpResponse.json({ error_code: 'auth.token_expired' }, { status: 401 })
          : new HttpResponse(null, { status: 204 })
      }),
      http.post(REFRESH_URL, () =>
        HttpResponse.json({ access_token: 'new-token', account: { email: 'a@example.com' } })
      ),
      http.post(LOGOUT_URL, ({ request }) => {
        logoutAuth = request.headers.get('Authorization')
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    try {
      await logoutSession()
    } finally {
      Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: undefined })
    }

    expect(unsubscribeAuth).toEqual(['Bearer old-token', 'Bearer new-token'])
    expect(logoutAuth).toBe('Bearer new-token')
    expect(getAuthSession().accessToken).toBeNull()
  })
})
