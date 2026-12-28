/**
 * "My organizations" API service module — backs the org-switcher.
 *
 * Fetch wrapper listing the authenticated account's linked orgs — mirrors
 * myPrizesService's shape (bare `fetch`, own error class).
 */

import { authorizedFetch } from '../../utils/authorizedFetch'

/** One org the account has claimed a prize in, in frontend (camelCase) shape. */
export interface MyOrganization {
  name: string
  slug: string
  claimCount: number
}

interface MyOrganizationResponse {
  name: string
  slug: string
  claim_count: number
}

interface ApiErrorBody {
  error_code?: string
}

/**
 * Thrown when the my-organizations endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class MyOrganizationsApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'MyOrganizationsApiError'
    this.errorCode = errorCode
    this.status = status
  }
}

export const myOrganizationsService = {
  /**
   * List the authenticated account's linked orgs, oldest-claimed first.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The account's linked orgs with a per-org claim count.
   */
  listMyOrganizations: async (accessToken: string): Promise<MyOrganization[]> => {
    const response = await authorizedFetch(
      '/api/public/customer-portal/account/organizations',
      accessToken
    )

    if (!response.ok) {
      const body = (await response.json().catch(() => ({}))) as ApiErrorBody
      throw new MyOrganizationsApiError(
        `Failed to load organizations (HTTP ${response.status})`,
        body.error_code ?? 'unknown',
        response.status
      )
    }

    const data = (await response.json()) as MyOrganizationResponse[]
    return data.map((o) => ({ name: o.name, slug: o.slug, claimCount: o.claim_count }))
  },
}

export default myOrganizationsService
