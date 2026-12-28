/**
 * Public organization API service module.
 *
 * Fetch wrapper for the unauthenticated organization-identity endpoint,
 * which backs the app header's "whose calendar am I looking at?" line.
 * Same `fetch`-based approach as `publicCalendarService` (this package has
 * no build-time access to mainline's axios client, and the endpoint needs
 * no auth headers).
 */

/** An organization's public identity, in frontend (camelCase) shape. */
export interface PublicOrganization {
  name: string
  slug: string
}

/** Error body shape returned by the backend's global error handlers. */
interface ApiErrorBody {
  error_code?: string
}

/**
 * Thrown when the public organization endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers can resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class OrganizationApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'OrganizationApiError'
    this.errorCode = errorCode
    this.status = status
  }
}

export const organizationService = {
  /**
   * Fetch an organization's public display name and slug.
   * @param orgSlug - The organization's public slug (from the `/kunde/<org_slug>` URL).
   * @returns The organization's public identity.
   */
  getOrganization: async (orgSlug: string): Promise<PublicOrganization> => {
    const response = await fetch(`/api/public/customer-portal/organization/${orgSlug}`)

    if (!response.ok) {
      const body = (await response.json().catch(() => ({}))) as ApiErrorBody
      throw new OrganizationApiError(
        `Failed to load organization (HTTP ${response.status})`,
        body.error_code ?? 'unknown',
        response.status
      )
    }

    return (await response.json()) as PublicOrganization
  },
}

export default organizationService
