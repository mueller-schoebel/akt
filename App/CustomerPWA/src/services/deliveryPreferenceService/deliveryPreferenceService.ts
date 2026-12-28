/**
 * Preferred delivery method (HAP-44) API service module.
 *
 * Fetch wrapper for reading/setting the authenticated account's preferred
 * delivery method in one org — mirrors contactService's shape.
 */

import { authorizedFetch } from '../../utils/authorizedFetch'

interface ApiErrorBody {
  error_code?: string
}

interface DeliveryPreferenceResponse {
  preferred_delivery_method: string | null
  available_methods: string[]
  applied_count?: number
}

/** The account's delivery preference in one org, in frontend shape. */
export interface DeliveryPreference {
  preferredDeliveryMethod: string | null
  availableMethods: string[]
  /** Only set after saving: how many still-"offen" prizes were switched. */
  appliedCount?: number
}

/**
 * Thrown when a delivery-preference endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class DeliveryPreferenceApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'DeliveryPreferenceApiError'
    this.errorCode = errorCode
    this.status = status
  }
}

/**
 * Parses a response, throwing a {@link DeliveryPreferenceApiError} for non-2xx.
 * @param response - The fetch Response.
 * @returns The mapped delivery preference.
 */
async function parse(response: Response): Promise<DeliveryPreference> {
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody
    throw new DeliveryPreferenceApiError(
      `Request failed (HTTP ${response.status})`,
      body.error_code ?? 'unknown',
      response.status
    )
  }
  const data = (await response.json()) as DeliveryPreferenceResponse
  return {
    preferredDeliveryMethod: data.preferred_delivery_method,
    availableMethods: data.available_methods ?? [],
    appliedCount: data.applied_count,
  }
}

export const deliveryPreferenceService = {
  /**
   * Read the account's preferred delivery method and the org's options.
   * @param orgSlug - The organization's public slug.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The preference (null if none) and selectable method names.
   */
  getPreference: async (orgSlug: string, accessToken: string): Promise<DeliveryPreference> =>
    parse(
      await authorizedFetch(
        `/api/public/customer-portal/account/delivery-preference/${orgSlug}`,
        accessToken
      )
    ),

  /**
   * Store the preference; the backend also applies it to still-"offen" prizes.
   * @param orgSlug - The organization's public slug.
   * @param deliveryMethod - The chosen delivery method's name.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The stored preference, including `appliedCount`.
   */
  setPreference: async (
    orgSlug: string,
    deliveryMethod: string,
    accessToken: string
  ): Promise<DeliveryPreference> =>
    parse(
      await authorizedFetch(
        `/api/public/customer-portal/account/delivery-preference/${orgSlug}`,
        accessToken,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ delivery_method: deliveryMethod }),
        }
      )
    ),
}

export default deliveryPreferenceService
