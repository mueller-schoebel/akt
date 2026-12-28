/**
 * deliveryPreferenceService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { deliveryPreferenceService } from './deliveryPreferenceService'

const URL = '*/api/public/customer-portal/account/delivery-preference/test-org'

describe('deliveryPreferenceService', () => {
  it('getPreference sends the token and maps the shape', async () => {
    let capturedAuth: string | null = null
    server.use(
      http.get(URL, ({ request }) => {
        capturedAuth = request.headers.get('Authorization')
        return HttpResponse.json({
          preferred_delivery_method: 'Abholung',
          available_methods: ['Versand', 'Abholung'],
        })
      })
    )

    const result = await deliveryPreferenceService.getPreference('test-org', 'my-token')

    expect(capturedAuth).toBe('Bearer my-token')
    expect(result).toEqual({
      preferredDeliveryMethod: 'Abholung',
      availableMethods: ['Versand', 'Abholung'],
      appliedCount: undefined,
    })
  })

  it('setPreference PUTs the chosen method and returns the applied count', async () => {
    let capturedBody: unknown = null
    server.use(
      http.put(URL, async ({ request }) => {
        capturedBody = await request.json()
        return HttpResponse.json({
          preferred_delivery_method: 'Abholung',
          available_methods: ['Versand', 'Abholung'],
          applied_count: 2,
        })
      })
    )

    const result = await deliveryPreferenceService.setPreference('test-org', 'Abholung', 'my-token')

    expect(capturedBody).toEqual({ delivery_method: 'Abholung' })
    expect(result.appliedCount).toBe(2)
  })

  it('throws DeliveryPreferenceApiError carrying the backend error code', async () => {
    server.use(
      http.put(URL, () =>
        HttpResponse.json(
          { error_code: 'customer.not_linked', message: 'raw backend text' },
          { status: 404 }
        )
      )
    )

    await expect(
      deliveryPreferenceService.setPreference('test-org', 'Abholung', 'my-token')
    ).rejects.toMatchObject({
      errorCode: 'customer.not_linked',
      status: 404,
      message: 'Request failed (HTTP 404)',
    })
  })
})
