/**
 * useAuthToken hook tests (in-memory session, #996).
 */

import { describe, it, expect, afterEach, vi } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { setAuthSession } from '../../utils/authSession'
import { useAuthToken } from './useAuthToken'

const REFRESH_URL = '*/api/public/customer-portal/account/session/refresh'

/**
 * Builds an unsigned JWT-shaped token expiring at the given time.
 * @param expMs - Expiry as epoch milliseconds.
 * @returns A `header.payload.signature` string.
 */
function makeJwt(expMs: number): string {
  const encode = (value: unknown) => btoa(JSON.stringify(value)).replace(/=+$/, '')
  return `${encode({ alg: 'HS256' })}.${encode({ exp: Math.floor(expMs / 1000) })}.sig`
}

describe('useAuthToken', () => {
  it('starts with no token and not restoring', () => {
    const { result } = renderHook(() => useAuthToken())

    expect(result.current.accessToken).toBeNull()
    expect(result.current.restoring).toBe(false)
  })

  it('setToken keeps token and email in memory only, never in localStorage', () => {
    const { result } = renderHook(() => useAuthToken())

    act(() => result.current.setToken('my-token', 'ada@example.com'))

    expect(result.current.accessToken).toBe('my-token')
    expect(result.current.email).toBe('ada@example.com')
    expect(localStorage.length).toBe(0)
  })

  it('rememberEmail fills the email of a session restored without one', () => {
    setAuthSession('my-token')
    const { result } = renderHook(() => useAuthToken())

    act(() => result.current.rememberEmail('ada@example.com'))

    expect(result.current.email).toBe('ada@example.com')
  })

  it('propagates setToken and clearToken to every mounted instance in the tab', () => {
    const { result: instanceA } = renderHook(() => useAuthToken())
    const { result: instanceB } = renderHook(() => useAuthToken())

    act(() => instanceA.current.setToken('shared-token', 'person@example.com'))
    expect(instanceB.current.accessToken).toBe('shared-token')
    expect(instanceB.current.email).toBe('person@example.com')

    act(() => instanceA.current.clearToken())
    expect(instanceB.current.accessToken).toBeNull()
    expect(instanceB.current.email).toBeNull()
  })

  describe('proactive refresh before expiry', () => {
    it('refreshes a token that expires within a minute', async () => {
      document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
      let csrfHeader: string | null = null
      server.use(
        http.post(REFRESH_URL, ({ request }) => {
          csrfHeader = request.headers.get('X-CSRF-TOKEN')
          return HttpResponse.json({
            access_token: 'fresh-token',
            account: { email: 'ada@example.com' },
          })
        })
      )
      const { result } = renderHook(() => useAuthToken())

      act(() => result.current.setToken(makeJwt(Date.now() + 30_000)))

      await waitFor(() => expect(result.current.accessToken).toBe('fresh-token'))
      expect(csrfHeader).toBe('csrf-1')
    })

    it('ends the session when the refresh proves it dead', async () => {
      document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
      server.use(
        http.post(REFRESH_URL, () =>
          HttpResponse.json({ error_code: 'auth.session_expired' }, { status: 401 })
        )
      )
      const { result } = renderHook(() => useAuthToken())

      act(() => result.current.setToken(makeJwt(Date.now() + 30_000)))

      await waitFor(() => expect(result.current.accessToken).toBeNull())
    })

    it('keeps the session when the refresh fails transiently (server error)', async () => {
      document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
      let calls = 0
      server.use(
        http.post(REFRESH_URL, () => {
          calls += 1
          return HttpResponse.json({}, { status: 503 })
        })
      )
      const token = makeJwt(Date.now() + 30_000)
      const { result } = renderHook(() => useAuthToken())

      act(() => result.current.setToken(token))

      await waitFor(() => expect(calls).toBe(1))
      expect(result.current.accessToken).toBe(token)
    })

    describe('with fake timers', () => {
      afterEach(() => {
        vi.useRealTimers()
      })

      it('refreshes at most every 30 s when the device clock runs ahead', async () => {
        vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
        document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
        let calls = 0
        server.use(
          http.post(REFRESH_URL, () => {
            calls += 1
            // Server time is behind: every fresh token already looks expired here.
            return HttpResponse.json({
              access_token: makeJwt(Date.now() - 3_600_000 - calls * 1000),
              account: { email: 'ada@example.com' },
            })
          })
        )
        const { result } = renderHook(() => useAuthToken())

        act(() => result.current.setToken(makeJwt(Date.now() - 3_600_000)))
        await act(() => vi.advanceTimersByTimeAsync(1_000))
        expect(calls).toBe(1)

        await act(() => vi.advanceTimersByTimeAsync(120_000))
        expect(calls).toBeGreaterThanOrEqual(4)
        expect(calls).toBeLessThanOrEqual(5)
      })

      it('retries a transiently failed refresh with backoff', async () => {
        vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
        document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
        let calls = 0
        server.use(
          http.post(REFRESH_URL, () => {
            calls += 1
            return HttpResponse.json({}, { status: 503 })
          })
        )
        const { result } = renderHook(() => useAuthToken())

        act(() => result.current.setToken(makeJwt(Date.now() + 30_000)))
        await act(() => vi.advanceTimersByTimeAsync(1_000))
        expect(calls).toBe(1)

        await act(() => vi.advanceTimersByTimeAsync(30_000))
        expect(calls).toBe(2)
        await act(() => vi.advanceTimersByTimeAsync(58_000))
        expect(calls).toBe(2)
        await act(() => vi.advanceTimersByTimeAsync(2_000))
        expect(calls).toBe(3)
        expect(result.current.accessToken).not.toBeNull()
      })
    })
  })
})
