/**
 * notificationPreferencesService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { notificationPreferencesService } from './notificationPreferencesService'

const URL = '*/api/public/customer-portal/account/notification-preferences'

describe('notificationPreferencesService', () => {
  describe('getPreferences', () => {
    it('maps both per-type flags from the response', async () => {
      server.use(
        http.get(URL, () =>
          HttpResponse.json({ notify_on_win: true, notify_on_door_open: false })
        )
      )

      const result = await notificationPreferencesService.getPreferences('my-token')

      expect(result).toEqual({ win: true, doorOpen: false })
    })

    it('sends the access token as a Bearer header', async () => {
      let capturedAuth: string | null = null
      server.use(
        http.get(URL, ({ request }) => {
          capturedAuth = request.headers.get('Authorization')
          return HttpResponse.json({ notify_on_win: false, notify_on_door_open: false })
        })
      )

      await notificationPreferencesService.getPreferences('my-token')

      expect(capturedAuth).toBe('Bearer my-token')
    })

    it('throws NotificationPreferencesApiError with the backend error_code on failure', async () => {
      server.use(
        http.get(URL, () =>
          HttpResponse.json(
            { error_code: 'customer_account.not_found', message: 'raw backend text' },
            { status: 404 }
          )
        )
      )

      await expect(notificationPreferencesService.getPreferences('my-token')).rejects.toMatchObject({
        errorCode: 'customer_account.not_found',
        status: 404,
        message: 'Request failed (HTTP 404)',
      })
    })
  })

  describe('updatePreferences', () => {
    it('sends only the changed flag and the access token, returning the persisted preferences', async () => {
      let capturedAuth: string | null = null
      let capturedBody: unknown
      server.use(
        http.put(URL, async ({ request }) => {
          capturedAuth = request.headers.get('Authorization')
          capturedBody = await request.json()
          return HttpResponse.json({ notify_on_win: true, notify_on_door_open: true })
        })
      )

      const result = await notificationPreferencesService.updatePreferences(
        { doorOpen: true },
        'my-token'
      )

      expect(result).toEqual({ win: true, doorOpen: true })
      expect(capturedAuth).toBe('Bearer my-token')
      expect(capturedBody).toEqual({ notify_on_door_open: true })
    })

    it('sends both flags when both are given', async () => {
      let capturedBody: unknown
      server.use(
        http.put(URL, async ({ request }) => {
          capturedBody = await request.json()
          return HttpResponse.json({ notify_on_win: false, notify_on_door_open: true })
        })
      )

      await notificationPreferencesService.updatePreferences(
        { win: false, doorOpen: true },
        'my-token'
      )

      expect(capturedBody).toEqual({ notify_on_win: false, notify_on_door_open: true })
    })

    it('throws NotificationPreferencesApiError with the backend error_code on failure', async () => {
      server.use(
        http.put(URL, () =>
          HttpResponse.json({ error_code: 'customer_account.not_found' }, { status: 404 })
        )
      )

      await expect(
        notificationPreferencesService.updatePreferences({ win: true }, 'my-token')
      ).rejects.toMatchObject({ errorCode: 'customer_account.not_found', status: 404 })
    })
  })
})
