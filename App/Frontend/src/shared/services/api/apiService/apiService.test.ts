import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { http, HttpResponse, delay } from 'msw'
import { server } from '@/tests/mswServer'
import { ApiError } from '@shared/types'
import { seedRefreshSession } from '@/tests/sessionHelpers'
import {
  clearAccessToken,
  getAccessToken,
  setAccessToken,
} from '@shared/services/auth/tokenStoreService'
import apiService from './apiService'

describe('apiService.getBlob', () => {
  it('returns the file and the server-suggested filename', async () => {
    server.use(
      http.get(
        '*/api/files/qr',
        () =>
          new HttpResponse('qr-png', {
            headers: {
              'Content-Type': 'image/png',
              'Content-Disposition': 'attachment; filename=los_2026_7.png',
            },
          })
      )
    )

    const { blob, filename } = await apiService.getBlob('/api/files/qr')

    // ASCII body: jsdom's XHR re-encodes non-ASCII bytes, which would skew the size.
    expect(blob.size).toBe(6)
    expect(filename).toBe('los_2026_7.png')
  })

  it('surfaces the error_code of a JSON error body despite the blob response type', async () => {
    server.use(
      http.get('*/api/files/qr', () =>
        HttpResponse.json(
          { error: 'Not configured', error_code: 'export.public_base_url_not_configured' },
          { status: 400 }
        )
      )
    )

    const error = await apiService.getBlob('/api/files/qr').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).errorCode).toBe('export.public_base_url_not_configured')
    expect((error as ApiError).code).toBe('400')
  })
})

describe('apiService token refresh', () => {
  beforeEach(() => {
    clearAccessToken()
    apiService.setUnauthorizedCallback(() => {})
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('sends the in-memory access token as Bearer header and credentials with every request', async () => {
    setAccessToken('mem-token')
    let auth: string | null = null
    server.use(
      http.get('*/api/things/1', ({ request }) => {
        auth = request.headers.get('Authorization')
        return HttpResponse.json({ status: 'success', data: { ok: true } })
      })
    )

    await apiService.get('/api/things/1')

    expect(auth).toBe('Bearer mem-token')
  })

  it('refreshes once for parallel 401s via cookie + CSRF header and retries with the new token', async () => {
    setAccessToken('expired')
    seedRefreshSession()
    let refreshCalls = 0
    let csrfHeader: string | null = null
    // Holds the refresh until both requests were rejected, so both 401s meet the same refresh.
    let rejected = 0
    let releaseRefresh: () => void = () => undefined
    const bothRejected = new Promise<void>((resolve) => {
      releaseRefresh = resolve
    })
    server.use(
      http.post('*/api/auth/refresh', async ({ request }) => {
        refreshCalls += 1
        csrfHeader = request.headers.get('X-CSRF-TOKEN')
        await bothRejected
        await delay(50)
        return HttpResponse.json({ access_token: 'fresh' })
      }),
      http.get('*/api/things/:id', ({ request }) => {
        if (request.headers.get('Authorization') === 'Bearer fresh') {
          return HttpResponse.json({ status: 'success', data: { ok: true } })
        }
        rejected += 1
        if (rejected === 2) releaseRefresh()
        return HttpResponse.json(
          { error: 'Token has expired', error_code: 'auth.token_expired' },
          { status: 401 }
        )
      })
    )

    const results = await Promise.all([
      apiService.get('/api/things/1'),
      apiService.get('/api/things/2'),
    ])

    expect(results).toHaveLength(2)
    expect(refreshCalls).toBe(1)
    expect(csrfHeader).toBe('test-csrf')
    expect(getAccessToken()).toBe('fresh')
    expect(localStorage.length).toBe(0)
  })

  it('logs the user out when there is no session cookie to renew the session with', async () => {
    setAccessToken('expired')
    const onUnauthorized = vi.fn()
    apiService.setUnauthorizedCallback(onUnauthorized)
    server.use(
      http.get('*/api/things/1', () =>
        HttpResponse.json(
          { error: 'Token has expired', error_code: 'auth.token_expired' },
          { status: 401 }
        )
      )
    )

    const error = await apiService.get('/api/things/1').catch((e: unknown) => e)

    expect(onUnauthorized).toHaveBeenCalledTimes(1)
    expect(getAccessToken()).toBeNull()
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).errorCode).toBe('auth.token_expired')
  })

  it('logs the user out when the server rejects the refresh cookie', async () => {
    setAccessToken('expired')
    seedRefreshSession()
    const onUnauthorized = vi.fn()
    apiService.setUnauthorizedCallback(onUnauthorized)
    server.use(
      http.post('*/api/auth/refresh', () => {
        // A dead session: the server deletes the cookies in the 401 response.
        document.cookie = 'csrf_refresh_token=; path=/; max-age=0'
        return HttpResponse.json(
          { error: 'revoked', error_code: 'auth.token_revoked' },
          { status: 401 }
        )
      }),
      http.get('*/api/things/1', () =>
        HttpResponse.json({ error: 'Token has expired' }, { status: 401 })
      )
    )

    await apiService.get('/api/things/1').catch(() => undefined)

    expect(onUnauthorized).toHaveBeenCalledTimes(1)
  })

  it('keeps the session when a refresh 401 token_revoked leaves the cookie in place and unchanged (#862)', async () => {
    // Grace-window race without Web Locks (or a lost rotation response): the family is still
    // alive server-side, so neither end the session nor replay the rejected cookie.
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    setAccessToken('expired')
    // Unique value: the rejected cookie is remembered module-wide.
    document.cookie = 'csrf_refresh_token=interceptor-unsettled; path=/'
    const onUnauthorized = vi.fn()
    apiService.setUnauthorizedCallback(onUnauthorized)
    let refreshCalls = 0
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return HttpResponse.json(
          { error: 'revoked', error_code: 'auth.token_revoked' },
          { status: 401 }
        )
      }),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      }),
      http.get('*/api/things/1', () =>
        HttpResponse.json(
          { error: 'Token has expired', error_code: 'auth.token_expired' },
          { status: 401 }
        )
      )
    )

    const settled = apiService.get('/api/things/1').catch((e: unknown) => e)
    for (let step = 0; step < 60; step += 1) await vi.advanceTimersByTimeAsync(50)
    const error = await settled

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe('401')
    expect((error as ApiError).errorCode).toBe('auth.token_expired')
    expect(refreshCalls).toBe(1)
    expect(logoutCalls).toBe(0)
    expect(onUnauthorized).not.toHaveBeenCalled()
    expect(getAccessToken()).toBe('expired')
  })

  it('ends the session cleanly, without a retry, when the absolute session lifetime is exceeded', async () => {
    setAccessToken('expired')
    seedRefreshSession()
    const onUnauthorized = vi.fn()
    apiService.setUnauthorizedCallback(onUnauthorized)
    let refreshCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return HttpResponse.json(
          { error: 'Session lifetime exceeded', error_code: 'auth.session_expired' },
          { status: 401 }
        )
      }),
      http.get('*/api/things/1', () =>
        HttpResponse.json({ error: 'Token has expired' }, { status: 401 })
      )
    )

    await apiService.get('/api/things/1').catch(() => undefined)

    expect(refreshCalls).toBe(1)
    expect(onUnauthorized).toHaveBeenCalledTimes(1)
    expect(getAccessToken()).toBeNull()
  })

  it('keeps the session when the refresh endpoint fails transiently', async () => {
    setAccessToken('expired')
    seedRefreshSession()
    const onUnauthorized = vi.fn()
    apiService.setUnauthorizedCallback(onUnauthorized)
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ error: 'boom' }, { status: 500 })),
      http.get('*/api/things/1', () =>
        HttpResponse.json({ error: 'Token has expired' }, { status: 401 })
      )
    )

    await apiService.get('/api/things/1').catch(() => undefined)

    expect(onUnauthorized).not.toHaveBeenCalled()
    expect(getAccessToken()).toBe('expired')
  })

  it('does not attempt a refresh for a failed login', async () => {
    seedRefreshSession()
    let refreshCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return HttpResponse.json({ access_token: 'x' })
      }),
      http.post('*/api/auth/login', () =>
        HttpResponse.json(
          { error: 'Invalid credentials', error_code: 'auth.invalid_credentials' },
          { status: 401 }
        )
      )
    )

    const error = await apiService.post('/api/auth/login', {}).catch((e: unknown) => e)

    expect(refreshCalls).toBe(0)
    expect((error as ApiError).errorCode).toBe('auth.invalid_credentials')
  })

  it('does not refresh or replay a wrong current password on the profile update (#954)', async () => {
    setAccessToken('valid')
    seedRefreshSession()
    const onUnauthorized = vi.fn()
    apiService.setUnauthorizedCallback(onUnauthorized)
    let refreshCalls = 0
    let profileCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return HttpResponse.json({ access_token: 'x' })
      }),
      http.put('*/api/auth/profile', () => {
        profileCalls += 1
        return HttpResponse.json(
          {
            error: 'Current password is incorrect',
            error_code: 'auth.reauth_invalid',
          },
          { status: 403 }
        )
      })
    )

    const error = await apiService.put('/api/auth/profile', {}).catch((e: unknown) => e)

    expect(refreshCalls).toBe(0)
    expect(profileCalls).toBe(1)
    expect(onUnauthorized).not.toHaveBeenCalled()
    expect(getAccessToken()).toBe('valid')
    expect((error as ApiError).errorCode).toBe('auth.reauth_invalid')
  })

  it('still refreshes and replays a profile update whose access token expired', async () => {
    setAccessToken('expired')
    seedRefreshSession()
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'fresh' })),
      http.put('*/api/auth/profile', ({ request }) =>
        request.headers.get('Authorization') === 'Bearer fresh'
          ? HttpResponse.json({ message: 'ok', user: { id: 1 } })
          : HttpResponse.json(
              { error: 'Token has expired', error_code: 'auth.token_expired' },
              { status: 401 }
            )
      )
    )

    await expect(apiService.put('/api/auth/profile', {})).resolves.toBeDefined()
    expect(getAccessToken()).toBe('fresh')
  })
})
