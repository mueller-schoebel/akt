/**
 * "My prizes" (HAP-23) API service module.
 *
 * Fetch wrapper for listing the authenticated account's own DrawAssignments
 * and proposing a delivery-method/address change — mirrors
 * customerAccountService's shape (bare `fetch`, own error class).
 */

import { authorizedFetch } from '../../utils/authorizedFetch'
import {
  toAssignment,
  type Assignment,
  type AssignmentChange,
  type AssignmentResponse,
  type DeliveryMethod,
  type DeliveryMethodResponse,
} from './myPrizesMappers'

interface ApiErrorBody {
  error_code?: string
}

/**
 * Thrown when a "my prizes" endpoint returns a non-2xx response. Carries
 * the backend's `error_code` so callers resolve a translated message
 * instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class MyPrizesApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'MyPrizesApiError'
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
  throw new MyPrizesApiError(
    `Request failed (HTTP ${response.status})`,
    body.error_code ?? 'unknown',
    response.status
  )
}

export const myPrizesService = {
  /**
   * List the authenticated account's own prize assignments in one org.
   * @param orgSlug - The organization's public slug.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The account's assignments.
   */
  listAssignments: async (orgSlug: string, accessToken: string): Promise<Assignment[]> => {
    const response = await authorizedFetch(
      `/api/public/customer-portal/account/assignments/${orgSlug}`,
      accessToken
    )

    if (!response.ok) return parseErrorAndThrow(response)

    const data = (await response.json()) as AssignmentResponse[]
    return data.map(toAssignment)
  },

  /**
   * List the authenticated account's own prize assignments across every
   * org it has ever claimed a prize in (HAP-45).
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The account's assignments, each tagged with `organizationName`/`organizationSlug`.
   */
  listAssignmentsAcrossOrgs: async (accessToken: string): Promise<Assignment[]> => {
    const response = await authorizedFetch(
      '/api/public/customer-portal/account/assignments',
      accessToken
    )

    if (!response.ok) return parseErrorAndThrow(response)

    const data = (await response.json()) as AssignmentResponse[]
    return data.map(toAssignment)
  },

  /**
   * List the org's configured delivery methods for a year (unauthenticated).
   * @param orgSlug - The organization's public slug.
   * @param year - The Advent-calendar year.
   * @returns The org's delivery methods.
   */
  listDeliveryMethods: async (orgSlug: string, year: number): Promise<DeliveryMethod[]> => {
    const response = await fetch(
      `/api/public/customer-portal/delivery-methods/${orgSlug}/${year}`
    )

    if (!response.ok) return parseErrorAndThrow(response)

    const data = (await response.json()) as DeliveryMethodResponse[]
    return data.map((m) => ({ id: m.id, name: m.name, isDefault: m.is_default }))
  },

  /**
   * Apply or propose a delivery-method/address change for one assignment.
   * @param orgSlug - The organization's public slug.
   * @param assignmentId - The assignment's id.
   * @param changes - The fields being changed.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The updated assignment.
   */
  proposeChange: async (
    orgSlug: string,
    assignmentId: number,
    changes: AssignmentChange,
    accessToken: string
  ): Promise<Assignment> => {
    const response = await authorizedFetch(
      `/api/public/customer-portal/account/assignments/${orgSlug}/${assignmentId}`,
      accessToken,
      {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          delivery_method: changes.deliveryMethod,
          street: changes.street,
          city: changes.city,
          postal_code: changes.postalCode,
        }),
      }
    )

    if (!response.ok) return parseErrorAndThrow(response)

    return toAssignment((await response.json()) as AssignmentResponse)
  },

  /**
   * Withdraw the account's own unresolved change request on one assignment (HAP-44).
   * @param orgSlug - The organization's public slug.
   * @param assignmentId - The assignment's id.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The updated assignment, with no pending change request.
   */
  withdrawChange: async (
    orgSlug: string,
    assignmentId: number,
    accessToken: string
  ): Promise<Assignment> => {
    const response = await authorizedFetch(
      `/api/public/customer-portal/account/assignments/${orgSlug}/${assignmentId}/change-request`,
      accessToken,
      { method: 'DELETE' }
    )

    if (!response.ok) return parseErrorAndThrow(response)

    return toAssignment((await response.json()) as AssignmentResponse)
  },
}

export default myPrizesService
