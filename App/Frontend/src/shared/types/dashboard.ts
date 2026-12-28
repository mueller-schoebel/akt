/**
 * Org-admin dashboard types for the Adventskalender Tombola frontend.
 */

import type { DrawAssignment } from './draw'

/**
 * PWA-vs-paper customer registration counts for one organization.
 */
export interface RegistrationBreakdown {
  pwa: number
  paper: number
}

/**
 * The org-admin dashboard's aggregate breakdowns (HAP-29).
 */
export interface DashboardStats {
  registration_breakdown: RegistrationBreakdown
  fulfillment_breakdown: Record<string, number>
  delivery_method_breakdown: Record<string, number>
  /** Assignments with an unresolved customer change request (year-scoped, HAP-44). */
  pending_change_requests: number
  /** Customers with an unresolved contact change (org-wide, HAP-44). */
  pending_contact_changes: number
}

/**
 * The dashboard's KPI row for one year (#1097): prizes, draw, and delivery progress.
 * Draw figures come from the year's latest draw only.
 */
export interface DashboardProgress {
  year: number
  /** Prize positions (items) of the year. */
  item_count: number
  /** Prize units: sum of the items' quantity. */
  unit_count: number
  /** Value in the organization's currency: sum of unit price times quantity. */
  total_value: number
  /** Whether a draw exists for the year. */
  has_draw: boolean
  /** Units with a winner. */
  drawn_units: number
  /** Units without a winner. */
  unassigned_units: number
  /** Units with a winner that were delivered (status "verteilt"). */
  delivered_units: number
  /** delivered_units / drawn_units as a 0..1 ratio; null when no unit has a winner. */
  delivery_rate: number | null
}

/** A draw assignment's delivery status (`DrawAssignment.status`). */
export type AssignmentStatus = DrawAssignment['status']

/** Units with a winner on one Advent door day, by delivery status (#1098). */
export type DeliveryDay = { day: number } & Record<AssignmentStatus, number>

/**
 * The dashboard's delivery chart for one year (#1098, spec O4): units of the
 * year's latest draw per door day and status.
 */
export interface DashboardDeliveryByDay {
  year: number
  /** Whether a draw exists for the year. */
  has_draw: boolean
  /** Always 24 entries, day 1 to 24. */
  days: DeliveryDay[]
  /** Units without a winner: nothing to deliver, so not part of `days`. */
  unassigned_units: number
}
