/**
 * publicCalendarService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { publicCalendarService } from './publicCalendarService'

describe('publicCalendarService', () => {
  describe('getCalendar', () => {
    it('calls GET /api/public/customer-portal/calendar/:orgSlug and maps snake_case fields', async () => {
      let capturedUrl = ''
      server.use(
        http.get(
          '*/api/public/customer-portal/calendar/test-org',
          ({ request }) => {
            capturedUrl = request.url
            return HttpResponse.json([
              {
                day: 1,
                locked: false,
                prizes: [
                  {
                    sponsor_name: 'Bäckerei Müller',
                    item_name: 'Adventskranz',
                    winning_number: 7,
                  },
                  {
                    sponsor_name: 'Buchhandlung Schmidt',
                    item_name: 'Gutschein',
                    winning_number: 8,
                  },
                ],
              },
              { day: 2, locked: true },
            ])
          }
        )
      )

      const result = await publicCalendarService.getCalendar('test-org')

      expect(capturedUrl).toContain('/api/public/customer-portal/calendar/test-org')
      expect(result).toEqual([
        {
          day: 1,
          locked: false,
          prizes: [
            {
              sponsorName: 'Bäckerei Müller',
              itemName: 'Adventskranz',
              winningNumber: 7,
            },
            {
              sponsorName: 'Buchhandlung Schmidt',
              itemName: 'Gutschein',
              winningNumber: 8,
            },
          ],
        },
        { day: 2, locked: true, prizes: [] },
      ])
    })

    it('throws PublicCalendarApiError with the backend error_code on 404', async () => {
      server.use(
        http.get('*/api/public/customer-portal/calendar/unknown-org', () =>
          HttpResponse.json(
            { error: 'not found', message: 'No organization found', error_code: 'organization.not_found' },
            { status: 404 }
          )
        )
      )

      await expect(publicCalendarService.getCalendar('unknown-org')).rejects.toMatchObject({
        errorCode: 'organization.not_found',
        status: 404,
        message: 'Failed to load calendar (HTTP 404)',
      })
    })
  })
})
