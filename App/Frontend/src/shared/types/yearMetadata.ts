/**
 * Year metadata types for the Adventskalender Tombola frontend.
 *
 * Types for managing per-year configuration and constraints for the tombola draw.
 */

/**
 * Metadata and configuration for a specific tombola year.
 *
 * Stores draw constraints and parameters for each tombola season.
 */
export interface YearMetadata {
  id: number
  year: number
  highest_ticket_number: number
  max_double_winners: number
  max_triple_winners: number
  /** Stored numbers above the highest number, at most the first 50; only sent when loading. */
  numbers_above_highest?: number[]
  created_at: string
  updated_at: string
}

/**
 * Form data for creating or editing year metadata.
 */
export interface YearMetadataFormData {
  highest_ticket_number: number
  max_double_winners: number
  max_triple_winners: number
}

/**
 * Validation error messages for year metadata form fields.
 *
 * Each property corresponds to a form field and contains error message if validation failed.
 */
export interface YearMetadataValidationErrors {
  highest_ticket_number?: string
  max_double_winners?: string
  max_triple_winners?: string
}
