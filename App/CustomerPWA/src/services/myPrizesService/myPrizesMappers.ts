/**
 * Types and snake_case-to-camelCase mapping for the "my prizes" (HAP-23) API.
 */

/** An assignment's fulfillment status, mirrored from the backend's German literals. */
export type AssignmentStatus = 'offen' | 'problem' | 'verteilt'

/** A pending, not-yet-reviewed change proposal. */
export interface PendingChangeRequest {
  deliveryMethod: string | null
  street: string | null
  city: string | null
  postalCode: string | null
  requestedAt: string
}

/** One of the account's own prize assignments, in frontend shape. */
export interface Assignment {
  id: number
  status: AssignmentStatus
  deliveryMethod: string
  pendingChangeRequest: PendingChangeRequest | null
  itemName: string | null
  donorName: string | null
  winningNumber: number | null
  year: number
  address: {
    street: string | null
    city: string | null
    postalCode: string | null
  }
  /** The org this assignment belongs to — only set by `listAssignmentsAcrossOrgs`. */
  organizationName?: string
  /** The org's public slug — only set by `listAssignmentsAcrossOrgs`. */
  organizationSlug?: string
}

/** One of the org's configured delivery methods. */
export interface DeliveryMethod {
  id: number
  name: string
  isDefault: boolean
}

/** A proposed change — only the fields being changed need be set. */
export interface AssignmentChange {
  deliveryMethod?: string
  street?: string
  city?: string
  postalCode?: string
}

interface PendingChangeRequestResponse {
  delivery_method: string | null
  street: string | null
  city: string | null
  postal_code: string | null
  requested_at: string
}

/** The raw, snake_case assignment shape returned by the backend. */
export interface AssignmentResponse {
  id: number
  status: AssignmentStatus
  delivery_method: string
  pending_change_request: PendingChangeRequestResponse | null
  item_name: string | null
  donor_name: string | null
  winning_number: number | null
  year: number
  address: { street: string | null; city: string | null; postal_code: string | null }
  organization_name?: string
  organization_slug?: string
}

/** The raw, snake_case delivery-method shape returned by the backend. */
export interface DeliveryMethodResponse {
  id: number
  name: string
  is_default: boolean
}

/**
 * Maps the backend's snake_case assignment shape to the frontend's camelCase one.
 * @param response - The raw assignment response from the API.
 * @returns The assignment in frontend shape.
 */
export function toAssignment(response: AssignmentResponse): Assignment {
  return {
    id: response.id,
    status: response.status,
    deliveryMethod: response.delivery_method,
    pendingChangeRequest: response.pending_change_request
      ? {
          deliveryMethod: response.pending_change_request.delivery_method,
          street: response.pending_change_request.street,
          city: response.pending_change_request.city,
          postalCode: response.pending_change_request.postal_code,
          requestedAt: response.pending_change_request.requested_at,
        }
      : null,
    itemName: response.item_name,
    donorName: response.donor_name,
    winningNumber: response.winning_number,
    year: response.year,
    address: {
      street: response.address.street,
      city: response.address.city,
      postalCode: response.address.postal_code,
    },
    ...(response.organization_name !== undefined && {
      organizationName: response.organization_name,
    }),
    ...(response.organization_slug !== undefined && {
      organizationSlug: response.organization_slug,
    }),
  }
}
