/**
 * authorizedFetch tests: bearer header, refresh + single retry on 401 (#996).
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { http, HttpResponse } from 'msw'
import { waitFor } from '@testing-library/react'
import { server } from '../../tests/mswServer'
import { getAuthSession, setAuthSession } from '../authSession'
import { authorizedFetch } from './authorizedFetch'

const URL = '/api/public/customer-portal/account/organizations'
const REFRESH_URL = '*/api/public/customer-portal/account/session/refresh'

/**
 * Answers 401 for `old-token`, 200 otherwise.
 * @returns The MSW handler.
 */
function rejectOldToken() {
  return http.get(`*${URL}`, ({ request }) =>
    request.headers.get('Authorization') === 'Bearer old-token'
      ? HttpResponse.json({ error_code: 'auth.token_expired' }, { status: 401 })
      : HttpResponse.json({ ok: true })
  )
}

describe('authorizedFetch', () => {
  beforeEach(() => {
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
  })

  it('sends the bearer token and keeps the caller headers', async () => {
    let authHeader: string | null = null
    let contentType: string | null = null
    server.use(
      http.post(`*${URL}`, ({ request }) => {
        authHeader = request.headers.get('Authorization')
        contentType = request.headers.get('Content-Type')
        return HttpResponse.json({})
      })
    )

    await authorizedFetch(URL, 'my-token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    })

    expect(authHeader).toBe('Bearer my-token')
    expect(contentType).toBe('application/json')
  })

  it('refreshes with the CSRF header on a 401 and retries once with the new token', async () => {
    setAuthSession('old-token')
    let csrfHeader: string | null = null
    server.use(
      rejectOldToken(),
      http.post(REFRESH_URL, ({ request }) => {
        csrfHeader = request.headers.get('X-CSRF-TOKEN')
        return HttpResponse.json({ access_token: 'new-token', account: { email: 'a@example.com' } })
      })
    )

    const response = await authorizedFetch(URL, 'old-token')

    expect(response.status).toBe(200)
    expect(csrfHeader).toBe('csrf-1')
    expect(getAuthSession().accessToken).toBe('new-token')
  })

  it('two parallel 401s share one refresh', async () => {
    setAuthSession('old-token')
    let refreshCalls = 0
    server.use(
      rejectOldToken(),
      http.post(REFRESH_URL, async () => {
        refreshCalls += 1
        await new Promise((resolve) => setTimeout(resolve, 20))
        return HttpResponse.json({ access_token: 'new-token', account: { email: 'a@example.com' } })
      })
    )

    const [first, second] = await Promise.all([
      authorizedFetch(URL, 'old-token'),
      authorizedFetch(URL, 'old-token'),
    ])

    expect(first.status).toBe(200)
    expect(second.status).toBe(200)
    expect(refreshCalls).toBe(1)
  })

  it('retries with an already-refreshed token without another refresh', async () => {
    setAuthSession('new-token')
    server.use(
      rejectOldToken(),
      http.post(REFRESH_URL, () => HttpResponse.json({}, { status: 500 }))
    )

    const response = await authorizedFetch(URL, 'old-token')

    expect(response.status).toBe(200)
    expect(getAuthSession().accessToken).toBe('new-token')
  })

  it('ends the session locally when the refresh proves it dead, and returns the 401', async () => {
    setAuthSession('old-token', 'ada@example.com')
    let logoutCalls = 0
    server.use(
      rejectOldToken(),
      http.post(REFRESH_URL, () =>
        HttpResponse.json({ error_code: 'auth.session_expired' }, { status: 401 })
      ),
      http.post('*/api/public/customer-portal/account/session/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({})
      })
    )

    const otherTab = new BroadcastChannel('customer-pwa:auth')
    const received: unknown[] = []
    otherTab.onmessage = (event) => received.push(event.data)

    const response = await authorizedFetch(URL, 'old-token')

    expect(response.status).toBe(401)
    expect(getAuthSession().accessToken).toBeNull()
    expect(getAuthSession().email).toBeNull()
    expect(logoutCalls).toBe(0)
    // The other tabs share the dead cookie and are told to drop their session.
    await waitFor(() => expect(received).toEqual(['logout']))
    otherTab.close()
  })

  it('keeps the session when the refresh fails on the network (offline)', async () => {
    setAuthSession('old-token')
    server.use(
      rejectOldToken(),
      http.post(REFRESH_URL, () => HttpResponse.error())
    )

    const response = await authorizedFetch(URL, 'old-token')

    expect(response.status).toBe(401)
    expect(getAuthSession().accessToken).toBe('old-token')
  })

  it('keeps the session on other errors', async () => {
    setAuthSession('my-token')
    server.use(http.get(`*${URL}`, () => HttpResponse.json({}, { status: 403 })))

    await authorizedFetch(URL, 'my-token')

    expect(getAuthSession().accessToken).toBe('my-token')
  })
})
