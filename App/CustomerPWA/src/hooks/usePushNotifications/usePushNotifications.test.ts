/**
 * usePushNotifications unit tests.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, waitFor, act } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { usePushNotifications } from './usePushNotifications'

function mockPushApis({ permission = 'default' as NotificationPermission } = {}) {
  const subscribeMock = vi.fn().mockResolvedValue({
    endpoint: 'https://push.example.com/abc',
    toJSON: () => ({
      endpoint: 'https://push.example.com/abc',
      keys: { p256dh: 'pub-key', auth: 'auth-secret' },
    }),
    unsubscribe: vi.fn().mockResolvedValue(true),
  })
  const getSubscriptionMock = vi.fn()

  vi.stubGlobal('Notification', {
    permission,
    requestPermission: vi.fn().mockResolvedValue('granted'),
  })
  vi.stubGlobal('PushManager', function PushManager() {})
  Object.defineProperty(navigator, 'serviceWorker', {
    configurable: true,
    value: {
      ready: Promise.resolve({
        pushManager: { subscribe: subscribeMock, getSubscription: getSubscriptionMock },
      }),
    },
  })

  return { subscribeMock, getSubscriptionMock }
}

describe('usePushNotifications', () => {
  beforeEach(() => {
    server.use(
      http.get('*/api/public/customer-portal/vapid-public-key', () =>
        HttpResponse.json({ public_key: 'the-public-key' })
      )
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('reports "unsupported" when the browser lacks the Push API', () => {
    vi.stubGlobal('Notification', undefined)

    const { result } = renderHook(() => usePushNotifications('my-token'))

    expect(result.current.permission).toBe('unsupported')
  })

  it('subscribes and reports the granted permission + subscribed state', async () => {
    const { subscribeMock } = mockPushApis()
    server.use(
      http.post('*/api/public/customer-portal/account/push/subscribe', () =>
        HttpResponse.json({ id: '1', endpoint: 'https://push.example.com/abc' })
      )
    )

    const { result } = renderHook(() => usePushNotifications('my-token'))

    await act(async () => {
      await result.current.enable()
    })

    await waitFor(() => expect(result.current.subscribed).toBe(true))
    expect(result.current.permission).toBe('granted')
    expect(subscribeMock).toHaveBeenCalledWith({
      userVisibleOnly: true,
      applicationServerKey: expect.any(Uint8Array),
    })
  })

  it('does not subscribe when permission is denied', async () => {
    mockPushApis()
    vi.stubGlobal('Notification', {
      permission: 'default',
      requestPermission: vi.fn().mockResolvedValue('denied'),
    })

    const { result } = renderHook(() => usePushNotifications('my-token'))

    await act(async () => {
      await result.current.enable()
    })

    expect(result.current.subscribed).toBe(false)
    expect(result.current.permission).toBe('denied')
  })

  it('sets an error_code when the backend rejects the subscription', async () => {
    mockPushApis()
    server.use(
      http.post('*/api/public/customer-portal/account/push/subscribe', () =>
        HttpResponse.json({ error_code: 'auth.customer_account_required' }, { status: 403 })
      )
    )

    const { result } = renderHook(() => usePushNotifications('my-token'))

    await act(async () => {
      await result.current.enable()
    })

    await waitFor(() =>
      expect(result.current.errorCode).toBe('auth.customer_account_required')
    )
    expect(result.current.subscribed).toBe(false)
  })

  it('replaces a device subscription owned by another account and retries once', async () => {
    const { subscribeMock, getSubscriptionMock } = mockPushApis()
    const staleUnsubscribe = vi.fn().mockResolvedValue(true)
    getSubscriptionMock.mockResolvedValue({ endpoint: 'https://push.example.com/abc', unsubscribe: staleUnsubscribe })
    subscribeMock.mockResolvedValueOnce({
      toJSON: () => ({ endpoint: 'https://push.example.com/abc', keys: { p256dh: 'k', auth: 'a' } }),
    })
    subscribeMock.mockResolvedValueOnce({
      toJSON: () => ({ endpoint: 'https://push.example.com/fresh', keys: { p256dh: 'k2', auth: 'a2' } }),
    })
    const posted: string[] = []
    server.use(
      http.post('*/api/public/customer-portal/account/push/subscribe', async ({ request }) => {
        const body = (await request.json()) as { endpoint: string }
        posted.push(body.endpoint)
        if (body.endpoint.endsWith('/abc')) {
          return HttpResponse.json({ error_code: 'push_subscription.owned_by_other_account' }, { status: 409 })
        }
        return HttpResponse.json({ id: '2', endpoint: body.endpoint })
      })
    )

    const { result } = renderHook(() => usePushNotifications('my-token'))
    await act(async () => {
      await result.current.enable()
    })

    await waitFor(() => expect(result.current.subscribed).toBe(true))
    expect(staleUnsubscribe).toHaveBeenCalledTimes(1)
    expect(subscribeMock).toHaveBeenCalledTimes(2)
    expect(posted).toEqual(['https://push.example.com/abc', 'https://push.example.com/fresh'])
    expect(result.current.errorCode).toBeNull()
  })

  it('gives up after one retry when the fresh subscription is rejected too', async () => {
    const { getSubscriptionMock } = mockPushApis()
    getSubscriptionMock.mockResolvedValue({ unsubscribe: vi.fn().mockResolvedValue(true) })
    let calls = 0
    server.use(
      http.post('*/api/public/customer-portal/account/push/subscribe', () => {
        calls += 1
        return HttpResponse.json({ error_code: 'push_subscription.owned_by_other_account' }, { status: 409 })
      })
    )

    const { result } = renderHook(() => usePushNotifications('my-token'))
    await act(async () => {
      await result.current.enable()
    })

    await waitFor(() =>
      expect(result.current.errorCode).toBe('push_subscription.owned_by_other_account')
    )
    expect(calls).toBe(2)
    expect(result.current.subscribed).toBe(false)
  })

  it('does nothing when there is no access token', async () => {
    const { subscribeMock } = mockPushApis()

    const { result } = renderHook(() => usePushNotifications(null))

    await act(async () => {
      await result.current.enable()
    })

    expect(subscribeMock).not.toHaveBeenCalled()
  })
})
