/**
 * Customer Account (Account Mode) API service module.
 *
 * Fetch wrapper for registration, login, and winning-number claims —
 * mirrors publicCalendarService's shape (bare `fetch`, own error class,
 * no axios/apiService dependency, per CustomerPWA's standalone-package status).
 */

import { authorizedFetch } from '../../utils/authorizedFetch'

/** An account, in frontend (camelCase) shape. */
export interface CustomerAccount {
  id: string
  email: string
  firstName: string | null
  lastName: string | null
}

/**
 * Access token + account returned by register/login. The refresh token is
 * never in the body: the backend sets it as an HttpOnly cookie (#996).
 */
export interface AuthResult {
  accessToken: string
  account: CustomerAccount
}

/** The claimed winning number's public-safe shape. */
export interface ClaimResult {
  number: number
  year: number
}

interface AccountResponse {
  id: string
  email: string
  first_name: string | null
  last_name: string | null
}

interface AuthTokensResponse {
  access_token: string
  account: AccountResponse
}

interface ClaimResponse {
  number: number
  year: number
}

interface ApiErrorBody {
  error_code?: string
}

/**
 * Thrown when a customer-account endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class CustomerAccountApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'CustomerAccountApiError'
    this.errorCode = errorCode
    this.status = status
  }
}

/**
 * Maps the backend's snake_case account shape to the frontend's camelCase one.
 * @param response - The raw account response from the API.
 * @returns The account in frontend shape.
 */
function toAccount(response: AccountResponse): CustomerAccount {
  return {
    id: response.id,
    email: response.email,
    firstName: response.first_name,
    lastName: response.last_name,
  }
}

/**
 * Parses a non-2xx response body and throws the corresponding error.
 * @param response - The failed fetch Response.
 * @returns Never returns — always throws.
 */
async function parseErrorAndThrow(response: Response): Promise<never> {
  const body = (await response.json().catch(() => ({}))) as ApiErrorBody
  throw new CustomerAccountApiError(
    `Request failed (HTTP ${response.status})`,
    body.error_code ?? 'unknown',
    response.status
  )
}

export const customerAccountService = {
  /**
   * Register a new customer PWA account.
   * @param email - Login email.
   * @param password - Plaintext password (min. 8 characters).
   * @returns Usable tokens and the created account.
   */
  register: async (email: string, password: string): Promise<AuthResult> => {
    const response = await fetch('/api/public/customer-portal/account/register', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    })

    if (!response.ok) return parseErrorAndThrow(response)

    const data = (await response.json()) as AuthTokensResponse
    return {
      accessToken: data.access_token,
      account: toAccount(data.account),
    }
  },

  /**
   * Log in to an existing customer PWA account.
   * @param email - Login email.
   * @param password - Plaintext password.
   * @returns Usable tokens and the account.
   */
  login: async (email: string, password: string): Promise<AuthResult> => {
    const response = await fetch('/api/public/customer-portal/account/login', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    })

    if (!response.ok) return parseErrorAndThrow(response)

    const data = (await response.json()) as AuthTokensResponse
    return {
      accessToken: data.access_token,
      account: toAccount(data.account),
    }
  },

  /**
   * Claim a winning number for the authenticated account.
   * @param orgSlug - The organization's public slug (from the URL).
   * @param claimSecret - The UUID printed on the physical ticket.
   * @param winningNumber - The winning number printed on the physical ticket (HAP-22) — required alongside `claimSecret`.
   * @param accessToken - The authenticated account's JWT access token.
   * @param preferredDeliveryMethod - Optional preferred delivery method for this org (HAP-44).
   * @returns The claimed winning number's public-safe shape.
   */
  claim: async (
    orgSlug: string,
    claimSecret: string,
    winningNumber: number,
    accessToken: string,
    preferredDeliveryMethod?: string
  ): Promise<ClaimResult> => {
    const response = await authorizedFetch(
      `/api/public/customer-portal/account/claim/${orgSlug}`,
      accessToken,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          claim_secret: claimSecret,
          winning_number: winningNumber,
          preferred_delivery_method: preferredDeliveryMethod || undefined,
        }),
      }
    )

    if (!response.ok) return parseErrorAndThrow(response)

    return (await response.json()) as ClaimResponse
  },
}

export default customerAccountService
