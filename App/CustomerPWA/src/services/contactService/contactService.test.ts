/**
 * contactService tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { contactService, ContactApiError } from './contactService'

describe('contactService', () => {
  it('maps a GET response to camelCase', async () => {
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: 'Ada',
          last_name: 'Lovelace',
          street: 'Main St 1',
          city: 'Berlin',
          postal_code: '10115',
          pending_contact_change: null,
        })
      )
    )

    const result = await contactService.getContact('test-org', 'token')

    expect(result.firstName).toBe('Ada')
    expect(result.pendingContactChange).toBeNull()
  })

  it('sends a PUT with snake_case fields and maps the response back', async () => {
    server.use(
      http.put('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: {
            first_name: 'Grace',
            last_name: 'Hopper',
            street: 'Navy Yard 1',
            city: 'Arlington',
            postal_code: '22202',
            requested_at: '2026-08-31T12:00:00+00:00',
          },
        })
      )
    )

    const result = await contactService.proposeContact(
      'test-org',
      {
        firstName: 'Grace',
        lastName: 'Hopper',
        street: 'Navy Yard 1',
        city: 'Arlington',
        postalCode: '22202',
      },
      'token'
    )

    expect(result.pendingContactChange?.city).toBe('Arlington')
  })

  it('throws ContactApiError with the backend error_code on failure', async () => {
    server.use(
      http.put('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json(
          { error_code: 'contact_change.first_name_required', message: 'nope' },
          { status: 400 }
        )
      )
    )

    await expect(
      contactService.proposeContact(
        'test-org',
        { firstName: '', lastName: 'Hopper', street: 'X', city: 'Y', postalCode: 'Z' },
        'token'
      )
    ).rejects.toMatchObject({
      errorCode: 'contact_change.first_name_required',
      message: 'Request failed (HTTP 400)',
    } satisfies Partial<ContactApiError>)
  })
})
