/**
 * customerAccountService unit tests.
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n'
import { CustomerAccountApiError, customerAccountService } from './customerAccountService'

describe('customerAccountService', () => {
  describe('register', () => {
    it('calls POST /register and returns the access token + account', async () => {
      let capturedBody: unknown
      server.use(
        http.post('*/api/public/customer-portal/account/register', async ({ request }) => {
          capturedBody = await request.json()
          return HttpResponse.json(
            {
              access_token: 'access-123',
              account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
            },
            { status: 201 }
          )
        })
      )

      const result = await customerAccountService.register('buyer@example.com', 'SecurePass123!')

      expect(capturedBody).toEqual({ email: 'buyer@example.com', password: 'SecurePass123!' })
      expect(result.accessToken).toBe('access-123')
      expect(result.account.email).toBe('buyer@example.com')
    })

    it('throws CustomerAccountApiError with the backend error_code on 409', async () => {
      server.use(
        http.post('*/api/public/customer-portal/account/register', () =>
          HttpResponse.json(
            { error: 'conflict', message: 'Email exists', error_code: 'customer_account.email_exists' },
            { status: 409 }
          )
        )
      )

      await expect(
        customerAccountService.register('dup@example.com', 'SecurePass123!')
      ).rejects.toMatchObject({
        errorCode: 'customer_account.email_exists',
        status: 409,
        message: 'Request failed (HTTP 409)',
      })
    })

    it('carries user.email_invalid for a malformed email, never the backend text (#1011)', async () => {
      server.use(
        http.post('*/api/public/customer-portal/account/register', () =>
          HttpResponse.json(
            { message: 'Invalid email format', error_code: 'user.email_invalid' },
            { status: 400 }
          )
        )
      )

      const error = await customerAccountService
        .register('not-an-email', 'SecurePass123!')
        .catch((e: unknown) => e)

      expect(error).toBeInstanceOf(CustomerAccountApiError)
      expect(error).toMatchObject({ errorCode: 'user.email_invalid', status: 400 })
      expect((error as Error).message).toBe('Request failed (HTTP 400)')
      expect(i18n.t(`errors.${(error as CustomerAccountApiError).errorCode}`)).toBe(
        'Bitte gib eine gültige E-Mail-Adresse ein.'
      )
    })
  })

  describe('login', () => {
    it('calls POST /login and returns the access token', async () => {
      server.use(
        http.post('*/api/public/customer-portal/account/login', () =>
          HttpResponse.json({
            access_token: 'access-456',
            account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
          })
        )
      )

      const result = await customerAccountService.login('buyer@example.com', 'SecurePass123!')

      expect(result.accessToken).toBe('access-456')
    })

    it('throws on wrong credentials', async () => {
      server.use(
        http.post('*/api/public/customer-portal/account/login', () =>
          HttpResponse.json(
            { error_code: 'customer_account.invalid_credentials', message: 'nope' },
            { status: 401 }
          )
        )
      )

      await expect(
        customerAccountService.login('buyer@example.com', 'WrongPass456!')
      ).rejects.toMatchObject({ errorCode: 'customer_account.invalid_credentials' })
    })
  })

  describe('claim', () => {
    it('calls POST /claim/:orgSlug with the access token and claim_secret', async () => {
      let capturedAuth: string | null = null
      let capturedBody: unknown
      server.use(
        http.post(
          '*/api/public/customer-portal/account/claim/test-org',
          async ({ request }) => {
            capturedAuth = request.headers.get('Authorization')
            capturedBody = await request.json()
            return HttpResponse.json({ number: 7, year: 2026 })
          }
        )
      )

      const result = await customerAccountService.claim('test-org', 'the-secret', 7, 'my-token')

      expect(capturedAuth).toBe('Bearer my-token')
      expect(capturedBody).toEqual({ claim_secret: 'the-secret', winning_number: 7 })
      expect(result).toEqual({ number: 7, year: 2026 })
    })

    it('throws with the backend error_code when already claimed', async () => {
      server.use(
        http.post('*/api/public/customer-portal/account/claim/test-org', () =>
          HttpResponse.json(
            { error_code: 'winning_number.already_claimed', message: 'nope' },
            { status: 409 }
          )
        )
      )

      await expect(
        customerAccountService.claim('test-org', 'the-secret', 7, 'my-token')
      ).rejects.toMatchObject({ errorCode: 'winning_number.already_claimed' })
    })
  })
})
