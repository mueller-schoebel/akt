/**
 * myPrizesService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { myPrizesService } from './myPrizesService'

describe('myPrizesService', () => {
  describe('listAssignments', () => {
    it('calls GET /assignments/:orgSlug with the access token and maps the shape', async () => {
      let capturedAuth: string | null = null
      server.use(
        http.get('*/api/public/customer-portal/account/assignments/test-org', ({ request }) => {
          capturedAuth = request.headers.get('Authorization')
          return HttpResponse.json([
            {
              id: 1,
              status: 'offen',
              delivery_method: 'Versand',
              pending_change_request: null,
              item_name: 'Adventskranz',
              winning_number: 7,
              year: 2026,
              address: { street: 'Hauptstr. 1', city: 'Berlin', postal_code: '10115' },
            },
          ])
        })
      )

      const result = await myPrizesService.listAssignments('test-org', 'my-token')

      expect(capturedAuth).toBe('Bearer my-token')
      expect(result).toEqual([
        {
          id: 1,
          status: 'offen',
          deliveryMethod: 'Versand',
          pendingChangeRequest: null,
          itemName: 'Adventskranz',
          winningNumber: 7,
          year: 2026,
          address: { street: 'Hauptstr. 1', city: 'Berlin', postalCode: '10115' },
        },
      ])
    })

    it('maps a pending change request', async () => {
      server.use(
        http.get('*/api/public/customer-portal/account/assignments/test-org', () =>
          HttpResponse.json([
            {
              id: 1,
              status: 'verteilt',
              delivery_method: 'Versand',
              pending_change_request: {
                delivery_method: 'Abholung',
                street: null,
                city: null,
                postal_code: null,
                requested_at: '2026-08-24T12:00:00+00:00',
              },
              item_name: 'Adventskranz',
              winning_number: 7,
              year: 2026,
              address: { street: null, city: null, postal_code: null },
            },
          ])
        )
      )

      const result = await myPrizesService.listAssignments('test-org', 'my-token')

      expect(result[0].pendingChangeRequest).toEqual({
        deliveryMethod: 'Abholung',
        street: null,
        city: null,
        postalCode: null,
        requestedAt: '2026-08-24T12:00:00+00:00',
      })
    })
  })

  describe('listDeliveryMethods', () => {
    it('calls GET /delivery-methods/:orgSlug/:year without auth', async () => {
      server.use(
        http.get('*/api/public/customer-portal/delivery-methods/test-org/2026', () =>
          HttpResponse.json([{ id: 1, name: 'Versand', is_default: true }])
        )
      )

      const result = await myPrizesService.listDeliveryMethods('test-org', 2026)

      expect(result).toEqual([{ id: 1, name: 'Versand', isDefault: true }])
    })
  })

  describe('proposeChange', () => {
    it('calls PUT /assignments/:orgSlug/:id with the changes and access token', async () => {
      let capturedAuth: string | null = null
      let capturedBody: unknown
      server.use(
        http.put(
          '*/api/public/customer-portal/account/assignments/test-org/1',
          async ({ request }) => {
            capturedAuth = request.headers.get('Authorization')
            capturedBody = await request.json()
            return HttpResponse.json({
              id: 1,
              status: 'offen',
              delivery_method: 'Abholung',
              pending_change_request: null,
              item_name: 'Adventskranz',
              winning_number: 7,
              year: 2026,
              address: { street: null, city: null, postal_code: null },
            })
          }
        )
      )

      const result = await myPrizesService.proposeChange(
        'test-org',
        1,
        { deliveryMethod: 'Abholung' },
        'my-token'
      )

      expect(capturedAuth).toBe('Bearer my-token')
      expect(capturedBody).toEqual({
        delivery_method: 'Abholung',
        street: undefined,
        city: undefined,
        postal_code: undefined,
      })
      expect(result.deliveryMethod).toBe('Abholung')
    })

    it('throws MyPrizesApiError with the backend error_code on 404', async () => {
      server.use(
        http.put('*/api/public/customer-portal/account/assignments/test-org/999', () =>
          HttpResponse.json(
            { error_code: 'draw_assignment.not_found', message: 'nope' },
            { status: 404 }
          )
        )
      )

      await expect(
        myPrizesService.proposeChange('test-org', 999, { deliveryMethod: 'Abholung' }, 'my-token')
      ).rejects.toMatchObject({
        errorCode: 'draw_assignment.not_found',
        status: 404,
        message: 'Request failed (HTTP 404)',
      })
    })
  })

  describe('withdrawChange', () => {
    it('calls DELETE .../change-request with the access token and maps the result', async () => {
      let capturedMethod: string | null = null
      server.use(
        http.delete(
          '*/api/public/customer-portal/account/assignments/test-org/1/change-request',
          ({ request }) => {
            capturedMethod = request.method
            return HttpResponse.json({
              id: 1,
              status: 'problem',
              delivery_method: 'Versand',
              pending_change_request: null,
              item_name: 'Adventskranz',
              winning_number: 7,
              year: 2026,
              address: { street: null, city: null, postal_code: null },
            })
          }
        )
      )

      const result = await myPrizesService.withdrawChange('test-org', 1, 'my-token')

      expect(capturedMethod).toBe('DELETE')
      expect(result.pendingChangeRequest).toBeNull()
    })

    it('throws MyPrizesApiError carrying the backend error code', async () => {
      server.use(
        http.delete(
          '*/api/public/customer-portal/account/assignments/test-org/1/change-request',
          () =>
            HttpResponse.json(
              { error_code: 'draw_assignment.no_pending_change', message: 'x' },
              { status: 400 }
            )
        )
      )

      await expect(myPrizesService.withdrawChange('test-org', 1, 'my-token')).rejects.toMatchObject({
        errorCode: 'draw_assignment.no_pending_change',
        status: 400,
      })
    })
  })
})
