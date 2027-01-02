/**
 * Donator management types for the Adventskalender Tombola frontend.
 *
 * Types for managing prize donators (sponsors who contribute items to the raffle).
 */

/**
 * Represents a donator (sponsor/prize contributor) in the tombola system.
 *
 * Donators are organizations or individuals who contribute items/prizes to the tombola.
 */
export interface Donator {
  id: number
  name: string
  street?: string | null
  house_number?: string | null
  city?: string | null
  postal_code?: string | null
  phone?: string | null
  email?: string | null
  notes?: string | null
  website_url?: string | null
  has_logo: boolean
  /** All prizes of this donor are drawn on one day per year; manual block assignments are locked. */
  raffle_items_on_single_day: boolean
  /** Only in the detail response: block assignments that switching the above on would remove. */
  removable_block_assignments?: number
  created_at: string
  updated_at: string
}

/**
 * Form data for creating or editing a donator.
 */
export interface DonatorFormData {
  name: string
  street?: string
  house_number?: string
  city?: string
  postal_code?: string
  phone?: string
  email?: string
  notes?: string
  website_url?: string
  raffle_items_on_single_day?: boolean
}

/**
 * Response of a donator update.
 */
export interface DonatorUpdateResult extends Donator {
  /** Block assignments removed by switching `raffle_items_on_single_day` on. */
  removed_block_assignments?: number
}

/**
 * Paginated API response containing donator list.
 */
export interface DonatorListResponse {
  donators: Donator[]
  total: number
  page: number
  per_page: number
  total_pages: number
  [key: string]: Donator[] | number
}
