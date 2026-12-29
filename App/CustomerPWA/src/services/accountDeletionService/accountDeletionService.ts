/**
 * Konto self-service account/org-data deletion API service module (HAP-50).
 *
 * Fetch wrapper mirroring contactService's error-handling shape.
 */

import { authorizedFetch } from '../../utils/authorizedFetch'

interface ApiErrorBody {
  error_code?: string
}

interface OrgDataDeletionResponse {
  deleted: boolean
  anonymized: boolean
  account_deleted: boolean
}

/**
 * Whether the calling account's org data was hard-deleted or anonymized, and
 * whether the account went too because no other org uses it (#84).
 */
export interface OrgDataDeletionResult {
  deleted: boolean
  anonymized: boolean
  accountDeleted: boolean
}

/**
 * Thrown when an account/org-data deletion endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers resolve a translated message
 * instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class AccountDeletionApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'AccountDeletionApiError'
    this.errorCode = errorCode
    this.status = status
  }
}

/**
 * Parses a non-2xx response body and throws the corresponding error.
 * @param response - The failed fetch Response.
 * @returns Never returns — always throws.
 */
async function parseErrorAndThrow(response: Response): Promise<never> {
  const body = (await response.json().catch(() => ({}))) as ApiErrorBody
  throw new AccountDeletionApiError(
    `Request failed (HTTP ${response.status})`,
    body.error_code ?? 'unknown',
    response.status
  )
}

export const accountDeletionService = {
  /**
   * Delete (or anonymize, if a prize history exists) the calling account's
   * data in one org. If no other org uses the account, it is deleted too.
   * @param orgSlug - The organization's public slug.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns Which outcome actually happened.
   */
  deleteOrgData: async (
    orgSlug: string,
    accessToken: string
  ): Promise<OrgDataDeletionResult> => {
    const response = await authorizedFetch(
      `/api/public/customer-portal/account/account/org-data/${orgSlug}`,
      accessToken,
      { method: 'DELETE' }
    )

    if (!response.ok) return parseErrorAndThrow(response)

    const data = (await response.json()) as OrgDataDeletionResponse
    return {
      deleted: data.deleted,
      anonymized: data.anonymized,
      accountDeleted: data.account_deleted,
    }
  },

  /**
   * Delete the calling account entirely, across every org.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns Resolves once the account is deleted.
   */
  deleteAccount: async (accessToken: string): Promise<void> => {
    const response = await authorizedFetch(
      '/api/public/customer-portal/account/account',
      accessToken,
      { method: 'DELETE' }
    )

    if (!response.ok) return parseErrorAndThrow(response)
  },
}

export default accountDeletionService
