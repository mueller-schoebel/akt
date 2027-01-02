/**
 * Customer Management types for the Adventskalender Tombola frontend.
 *
 * Types for managing customers (participants) and their winning lottery numbers.
 */

/**
 * Represents a single lottery winning number assigned to a customer.
 */
export interface WinningNumber {
  id: number
  /** Null for a blank ticket not yet linked to a customer. */
  customer_id: number | null
  number: number
  year: number
  created_at: string
  /** When the ticket was claimed after its year's draw (UTC with offset), else null. */
  late_claimed_at: string | null
}

/** Who created a customer: the organizer, or the customer through the app. */
export type CustomerDataOrigin = 'organizer' | 'customer'

/** Ticket assignment status filter for the admin ticket list. */
export type WinningNumberStatus = 'all' | 'assigned' | 'unassigned'

/** Image format of a downloadable ticket QR code. */
export type QrCodeFormat = 'png' | 'svg'

/**
 * A ticket row in the admin "Lose & QR" list, blank or assigned.
 */
export interface WinningNumberListItem extends WinningNumber {
  /** Claim deep link the ticket's QR code encodes. */
  claim_url: string
  /** Linked customer's full name, null for a blank ticket. */
  customer_name: string | null
  /** Who created the linked customer; null if unknown or a blank ticket. */
  customer_data_origin: CustomerDataOrigin | null
}

/**
 * Paginated API response containing a year's tickets.
 */
export interface WinningNumberListResponse {
  winning_numbers: WinningNumberListItem[]
  total: number
  page: number
  per_page: number
  total_pages: number
  [key: string]: WinningNumberListItem[] | number
}

/** What deleting a customer would do. */
export interface CustomerDeletionPreview {
  /** `anonymized` when a winning number is part of a draw */
  outcome: 'deleted' | 'anonymized'
  /** Prizes not handed out yet */
  open_prizes: number
}

/**
 * Represents a customer (participant) in the tombola system.
 *
 * Customers can be assigned winning lottery numbers and receive prizes.
 */
export interface Customer {
  id: number
  first_name: string
  last_name: string
  email?: string | null
  phone?: string | null
  street?: string | null
  city?: string | null
  postal_code?: string | null
  notes?: string | null
  /** Who created the customer; null if unknown (older records). */
  data_origin?: CustomerDataOrigin | null
  winning_numbers: WinningNumber[]
  created_at: string
  updated_at: string
  pending_contact_change?: {
    first_name: string
    last_name: string
    street: string
    city: string
    postal_code: string
    requested_at: string
  } | null
}

/**
 * Form data for creating or editing a customer.
 */
export interface CustomerFormData {
  first_name: string
  last_name: string
  email?: string
  phone?: string
  street?: string
  city?: string
  postal_code?: string
  notes?: string
  winning_numbers?: Array<{
    number: number
    year: number
  }>
}

/**
 * Paginated API response containing customer list.
 */
export interface CustomerListResponse {
  customers: Customer[]
  total: number
  page: number
  per_page: number
  total_pages: number
  [key: string]: Customer[] | number
}

/**
 *
 */
export interface WinningNumberFormData {
  number: number
  year: number
}
