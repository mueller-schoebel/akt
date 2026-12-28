/**
 * UsageStatsPanel Component Styles
 *
 * Colocated styles for the UsageStatsPanel component.
 */

/**
 * Whole panel (and its loading card) - bottom margin to separate from the content below
 */
export const section = {
  marginBottom: 16,
} as const

/**
 * Usage tile row - bottom margin to separate it from the chart below
 */
export const row = {
  marginBottom: 16,
} as const

/**
 * Demo note under the chart - small gap above it
 */
export const note = {
  display: 'block',
  marginTop: 8,
} as const

/**
 * Error alert - bottom margin to match the row spacing
 */
export const alert = {
  marginBottom: 16,
} as const
