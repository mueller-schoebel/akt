/**
 * Types for the Excel donator/item import feature.
 */

/** One draft item (prize) parsed from the uploaded workbook. */
export interface DraftItem {
  name: string
  quantity: number
  unit_price: number
  notes: string
  raffle_start_day: number
  raffle_end_day: number
  value_missing: boolean
  quantity_missing: boolean
  merged_row_count: number
  /** True if the source min./max. Tag values were out of range and had to be corrected. */
  range_invalid: boolean
  /** True if the item name exceeds the backend's 200-character limit. */
  name_too_long: boolean
}

/** One draft donor, with its aggregated notes and its items. */
export interface DraftDonator {
  name: string
  email: string | null
  notes: string | null
  items: DraftItem[]
  /** True if the donor name exceeds the backend's 100-character limit. */
  name_too_long: boolean
}

/** Response body of `POST /api/donators/import/preview`. */
export interface ImportPreviewResponse {
  donors: DraftDonator[]
}

/** Response body of `POST /api/donators/import/commit`. */
export interface ImportCommitResult {
  donators_created: number
  items_created: number
}
