/**
 * accountDeletionService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { accountDeletionService, AccountDeletionApiError } from './accountDeletionService'

describe('accountDeletionService', () => {
  describe('deleteOrgData', () => {
    it('sends a DELETE with the token and returns the outcome', async () => {
      let capturedAuth: string | null = null
      server.use(
        http.delete(
          '*/api/public/customer-portal/account/account/org-data/test-org',
          ({ request }) => {
            capturedAuth = request.headers.get('Authorization')
            return HttpResponse.json({ deleted: false, anonymized: true, account_deleted: true })
          }
        )
      )

      const result = await accountDeletionService.deleteOrgData('test-org', 'my-token')

      expect(capturedAuth).toBe('Bearer my-token')
      expect(result).toEqual({ deleted: false, anonymized: true, accountDeleted: true })
    })

    it('throws AccountDeletionApiError with the error_code, never the backend text', async () => {
      server.use(
        http.delete('*/api/public/customer-portal/account/account/org-data/test-org', () =>
          HttpResponse.json(
            { error_code: 'customer.not_linked', message: 'raw backend text' },
            { status: 404 }
          )
        )
      )

      const promise = accountDeletionService.deleteOrgData('test-org', 'my-token')

      await expect(promise).rejects.toBeInstanceOf(AccountDeletionApiError)
      await expect(promise).rejects.toMatchObject({
        errorCode: 'customer.not_linked',
        status: 404,
        message: 'Request failed (HTTP 404)',
      })
    })
  })

  describe('deleteAccount', () => {
    it('throws AccountDeletionApiError with the error_code, never the backend text', async () => {
      server.use(
        http.delete('*/api/public/customer-portal/account/account', () =>
          HttpResponse.json(
            { error_code: 'customer_account.not_found', message: 'raw backend text' },
            { status: 404 }
          )
        )
      )

      await expect(accountDeletionService.deleteAccount('my-token')).rejects.toMatchObject({
        errorCode: 'customer_account.not_found',
        status: 404,
        message: 'Request failed (HTTP 404)',
      })
    })

    it('falls back to errorCode "unknown" when the body has none', async () => {
      server.use(
        http.delete(
          '*/api/public/customer-portal/account/account',
          () => new HttpResponse('not json', { status: 500 })
        )
      )

      await expect(accountDeletionService.deleteAccount('my-token')).rejects.toMatchObject({
        errorCode: 'unknown',
        status: 500,
        message: 'Request failed (HTTP 500)',
      })
    })
  })
})
