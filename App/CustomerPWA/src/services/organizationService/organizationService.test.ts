/**
 * organizationService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { organizationService, OrganizationApiError } from './organizationService'

describe('organizationService', () => {
  describe('getOrganization', () => {
    it('calls GET /api/public/customer-portal/organization/:orgSlug', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/public/customer-portal/organization/test-org', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({
            name: 'Gewerbeverein Musterstadt',
            slug: 'test-org',
          })
        })
      )

      const result = await organizationService.getOrganization('test-org')

      expect(capturedUrl).toContain('/api/public/customer-portal/organization/test-org')
      expect(result).toEqual({ name: 'Gewerbeverein Musterstadt', slug: 'test-org' })
    })

    it('throws an OrganizationApiError carrying the backend error_code', async () => {
      server.use(
        http.get('*/api/public/customer-portal/organization/nope', () =>
          HttpResponse.json(
            { error_code: 'organization.not_found', message: 'No organization found' },
            { status: 404 }
          )
        )
      )

      await expect(organizationService.getOrganization('nope')).rejects.toMatchObject({
        name: 'OrganizationApiError',
        errorCode: 'organization.not_found',
        status: 404,
        message: 'Failed to load organization (HTTP 404)',
      })
    })

    it('falls back to a generic error code when the body carries none', async () => {
      server.use(
        http.get('*/api/public/customer-portal/organization/broken', () =>
          HttpResponse.text('upstream exploded', { status: 500 })
        )
      )

      await expect(
        organizationService.getOrganization('broken')
      ).rejects.toBeInstanceOf(OrganizationApiError)
    })
  })
})
