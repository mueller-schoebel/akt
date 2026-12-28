/**
 * Konto contact-details self-service API service module.
 *
 * Fetch wrapper for reading/proposing the authenticated account's standalone
 * name+address for one org — mirrors myPrizesService's shape.
 */

import { authorizedFetch } from '../../utils/authorizedFetch'
import { toContact, type Contact, type ContactInput, type ContactResponse } from './contactMappers'

interface ApiErrorBody {
  error_code?: string
}

/**
 * Thrown when a contact-details endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class ContactApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'ContactApiError'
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
  throw new ContactApiError(
    `Request failed (HTTP ${response.status})`,
    body.error_code ?? 'unknown',
    response.status
  )
}

export const contactService = {
  /**
   * Read the authenticated account's contact details for one org.
   * @param orgSlug - The organization's public slug.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The account's contact details for this org.
   */
  getContact: async (orgSlug: string, accessToken: string): Promise<Contact> => {
    const response = await authorizedFetch(
      `/api/public/customer-portal/account/contact/${orgSlug}`,
      accessToken
    )

    if (!response.ok) return parseErrorAndThrow(response)

    return toContact((await response.json()) as ContactResponse)
  },

  /**
   * Propose a name/address change — always queued for organizer review.
   * @param orgSlug - The organization's public slug.
   * @param contact - The full contact-details submission.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The contact details, with the new pending change reflected.
   */
  proposeContact: async (
    orgSlug: string,
    contact: ContactInput,
    accessToken: string
  ): Promise<Contact> => {
    const response = await authorizedFetch(
      `/api/public/customer-portal/account/contact/${orgSlug}`,
      accessToken,
      {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          first_name: contact.firstName,
          last_name: contact.lastName,
          street: contact.street,
          city: contact.city,
          postal_code: contact.postalCode,
        }),
      }
    )

    if (!response.ok) return parseErrorAndThrow(response)

    return toContact((await response.json()) as ContactResponse)
  },
}

export default contactService
