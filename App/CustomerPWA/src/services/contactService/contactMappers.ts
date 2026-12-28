/**
 * Types and snake_case-to-camelCase mapping for the Konto contact-details
 * self-service API.
 */

/** A pending, not-yet-reviewed contact change. */
export interface PendingContactChange {
  firstName: string
  lastName: string
  street: string
  city: string
  postalCode: string
  requestedAt: string
}

/** The calling account's contact details for one org, in frontend shape. */
export interface Contact {
  /** The account's login email — the server is the only source (the JWT carries no email claim). */
  email: string | null
  firstName: string | null
  lastName: string | null
  street: string | null
  city: string | null
  postalCode: string | null
  pendingContactChange: PendingContactChange | null
}

/** A contact-details submission — all fields required. */
export interface ContactInput {
  firstName: string
  lastName: string
  street: string
  city: string
  postalCode: string
}

interface PendingContactChangeResponse {
  first_name: string
  last_name: string
  street: string
  city: string
  postal_code: string
  requested_at: string
}

/** The raw, snake_case contact shape returned by the backend. */
export interface ContactResponse {
  email: string | null
  first_name: string | null
  last_name: string | null
  street: string | null
  city: string | null
  postal_code: string | null
  pending_contact_change: PendingContactChangeResponse | null
}

/**
 * Maps the backend's snake_case contact shape to the frontend's camelCase one.
 * @param response - The raw contact response from the API.
 * @returns The contact in frontend shape.
 */
export function toContact(response: ContactResponse): Contact {
  return {
    email: response.email ?? null,
    firstName: response.first_name,
    lastName: response.last_name,
    street: response.street,
    city: response.city,
    postalCode: response.postal_code,
    pendingContactChange: response.pending_contact_change
      ? {
          firstName: response.pending_contact_change.first_name,
          lastName: response.pending_contact_change.last_name,
          street: response.pending_contact_change.street,
          city: response.pending_contact_change.city,
          postalCode: response.pending_contact_change.postal_code,
          requestedAt: response.pending_contact_change.requested_at,
        }
      : null,
  }
}
