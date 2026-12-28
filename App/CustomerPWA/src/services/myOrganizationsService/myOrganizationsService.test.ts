/**
 * myOrganizationsService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { myOrganizationsService, MyOrganizationsApiError } from './myOrganizationsService'

describe('myOrganizationsService', () => {
  describe('listMyOrganizations', () => {
    it('maps the backend response to camelCase', async () => {
      server.use(
        http.get('*/api/public/customer-portal/account/organizations', ({ request }) => {
          expect(request.headers.get('Authorization')).toBe('Bearer test-token')
          return HttpResponse.json([
            { name: 'Sportverein Falken 04', slug: 'falken04', claim_count: 3 },
          ])
        })
      )

      const result = await myOrganizationsService.listMyOrganizations('test-token')

      expect(result).toEqual([{ name: 'Sportverein Falken 04', slug: 'falken04', claimCount: 3 }])
    })

    it('throws a MyOrganizationsApiError carrying the backend error_code', async () => {
      server.use(
        http.get('*/api/public/customer-portal/account/organizations', () =>
          HttpResponse.json({ error_code: 'auth.forbidden', message: 'nope' }, { status: 403 })
        )
      )

      const promise = myOrganizationsService.listMyOrganizations('bad-token')

      await expect(promise).rejects.toBeInstanceOf(MyOrganizationsApiError)
      await expect(promise).rejects.toMatchObject({
        errorCode: 'auth.forbidden',
        status: 403,
        message: 'Failed to load organizations (HTTP 403)',
      })
    })
  })
})
