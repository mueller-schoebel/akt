/**
 * Draw/Raffle types for the Adventskalender Tombola frontend.
 *
 * Types for managing the tombola draw process, assignments, and results.
 * A draw ("Ziehung") assigns prizes (items) to winning lottery numbers.
 */

/**
 * A customer-submitted delivery-method/address change awaiting organizer
 * accept/reject (HAP-23/HAP-24). Only the fields being changed are non-null.
 */
export interface DrawAssignmentPendingChange {
  delivery_method: string | null
  street: string | null
  city: string | null
  postal_code: string | null
  requested_at: string
}

/**
 * Represents a single prize assignment result from the draw.
 *
 * Shows which prize (item) was assigned to which winning number and delivery method.
 */
export interface DrawAssignment {
  id: number
  item_id: number
  item_name: string
  item_value: number | null
  winning_number: number
  customer_id: number | null
  customer_name: string | null
  customer_address: string | null
  day: number
  block_id?: number | null
  block_name?: string | null
  notes: string | null
  status: 'offen' | 'verteilt' | 'problem'
  delivery_method: string
  pending_change_request: DrawAssignmentPendingChange | null
  address_snapshot: { street: string | null; city: string | null; postal_code: string | null } | null
}

/**
 * Summary statistics for a draw operation.
 *
 * Provides high-level metrics about the draw results.
 */
export interface DrawStatistics {
  items_assigned: number
  items_unassigned: number
  unique_winners: number
  days_with_draws: number
}

/**
 * Complete details of a single draw execution.
 *
 * Contains all assignments and statistics for one draw operation.
 */
export interface DrawResultsDetail {
  year: number
  draw_at: string
  total_items: number
  total_assignments: number
  assignments: DrawAssignment[]
  statistics: DrawStatistics
}

/**
 * Persistent record of a completed draw.
 *
 * Stores draw results with metadata for later retrieval and analysis.
 */
export interface DrawResult {
  id: number
  year: number
  draw_at: string
  results: DrawResultsDetail
  /** Donors whose prizes were all drawn on one day; null if the draw did not record it. */
  single_day_donators?: { id: number; name: string }[] | null
  created_at: string
  updated_at: string
}

/**
 * Request payload for initiating a draw operation.
 */
export interface DrawRequest {
  force?: boolean
}

/**
 *
 */
export interface DrawListResponse {
  draws: DrawResult[]
  total: number
}
