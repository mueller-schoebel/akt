/**
 * pushSubscriptionService unit tests.
 */

import { describe, it, expect, vi, afterEach } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { pushSubscriptionService } from './pushSubscriptionService'

describe('pushSubscriptionService', () => {
  describe('getVapidPublicKey', () => {
    it('returns the public key from the response', async () => {
      server.use(
        http.get('*/api/public/customer-portal/vapid-public-key', () =>
          HttpResponse.json({ public_key: 'the-public-key' })
        )
      )

      const result = await pushSubscriptionService.getVapidPublicKey()

      expect(result).toBe('the-public-key')
    })
  })

  describe('subscribe', () => {
    it('calls POST /subscribe with the access token and subscription payload', async () => {
      let capturedAuth: string | null = null
      let capturedBody: unknown
      server.use(
        http.post(
          '*/api/public/customer-portal/account/push/subscribe',
          async ({ request }) => {
            capturedAuth = request.headers.get('Authorization')
            capturedBody = await request.json()
            return HttpResponse.json({ id: '1', endpoint: 'https://push.example.com/abc' })
          }
        )
      )

      await pushSubscriptionService.subscribe(
        'https://push.example.com/abc',
        'pub-key',
        'auth-secret',
        'my-token'
      )

      expect(capturedAuth).toBe('Bearer my-token')
      expect(capturedBody).toEqual({
        endpoint: 'https://push.example.com/abc',
        keys: { p256dh: 'pub-key', auth: 'auth-secret' },
      })
    })

    it('throws PushSubscriptionApiError with the backend error_code on failure', async () => {
      server.use(
        http.post('*/api/public/customer-portal/account/push/subscribe', () =>
          HttpResponse.json(
            { error_code: 'auth.customer_account_required', message: 'raw backend text' },
            { status: 403 }
          )
        )
      )

      await expect(
        pushSubscriptionService.subscribe('endpoint', 'key', 'auth', 'token')
      ).rejects.toMatchObject({
        errorCode: 'auth.customer_account_required',
        status: 403,
        message: 'Request failed (HTTP 403)',
      })
    })
  })

  describe('unsubscribe', () => {
    it('calls POST /unsubscribe with the access token and endpoint', async () => {
      let capturedAuth: string | null = null
      let capturedBody: unknown
      server.use(
        http.post(
          '*/api/public/customer-portal/account/push/unsubscribe',
          async ({ request }) => {
            capturedAuth = request.headers.get('Authorization')
            capturedBody = await request.json()
            return new HttpResponse(null, { status: 204 })
          }
        )
      )

      await pushSubscriptionService.unsubscribe('https://push.example.com/abc', 'my-token')

      expect(capturedAuth).toBe('Bearer my-token')
      expect(capturedBody).toEqual({ endpoint: 'https://push.example.com/abc' })
    })

    it('does not throw on a 404 (already removed)', async () => {
      server.use(
        http.post('*/api/public/customer-portal/account/push/unsubscribe', () =>
          HttpResponse.json({ error_code: 'push_subscription.not_found' }, { status: 404 })
        )
      )

      await expect(
        pushSubscriptionService.unsubscribe('endpoint', 'token')
      ).resolves.toBeUndefined()
    })
  })

  describe('removeThisDevice', () => {
    afterEach(() => {
      Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: undefined })
    })

    function stubRegistration(subscription: { endpoint: string; unsubscribe: () => Promise<boolean> } | null) {
      Object.defineProperty(navigator, 'serviceWorker', {
        configurable: true,
        value: {
          getRegistration: vi.fn().mockResolvedValue({
            pushManager: { getSubscription: vi.fn().mockResolvedValue(subscription) },
          }),
        },
      })
    }

    it('removeFromBrowser unsubscribes the browser without a backend call', async () => {
      const browserUnsubscribe = vi.fn().mockResolvedValue(true)
      stubRegistration({ endpoint: 'https://push.example.com/abc', unsubscribe: browserUnsubscribe })

      await pushSubscriptionService.removeFromBrowser()

      expect(browserUnsubscribe).toHaveBeenCalledTimes(1)
    })

    it('removeFromBrowser never rejects', async () => {
      stubRegistration({
        endpoint: 'https://push.example.com/abc',
        unsubscribe: vi.fn().mockRejectedValue(new Error('gone')),
      })

      await expect(pushSubscriptionService.removeFromBrowser()).resolves.toBeUndefined()
    })

    it('removes the backend row first, then the browser subscription', async () => {
      const order: string[] = []
      const browserUnsubscribe = vi.fn(async () => {
        order.push('browser')
        return true
      })
      stubRegistration({ endpoint: 'https://push.example.com/abc', unsubscribe: browserUnsubscribe })
      server.use(
        http.post('*/api/public/customer-portal/account/push/unsubscribe', () => {
          order.push('backend')
          return new HttpResponse(null, { status: 204 })
        })
      )

      await pushSubscriptionService.removeThisDevice('my-token')

      expect(order).toEqual(['backend', 'browser'])
    })

    it('still drops the browser subscription and never rejects when the backend call fails', async () => {
      const browserUnsubscribe = vi.fn().mockResolvedValue(true)
      stubRegistration({ endpoint: 'https://push.example.com/abc', unsubscribe: browserUnsubscribe })
      server.use(
        http.post('*/api/public/customer-portal/account/push/unsubscribe', () =>
          HttpResponse.json({ error_code: 'generic' }, { status: 500 })
        )
      )

      await expect(pushSubscriptionService.removeThisDevice('my-token')).resolves.toBeUndefined()
      expect(browserUnsubscribe).toHaveBeenCalledTimes(1)
    })

    it('does nothing without a service worker or subscription', async () => {
      await expect(pushSubscriptionService.removeThisDevice('my-token')).resolves.toBeUndefined()
      stubRegistration(null)
      await expect(pushSubscriptionService.removeThisDevice('my-token')).resolves.toBeUndefined()
    })
  })
})
