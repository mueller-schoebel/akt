/**
 * Border Radius Token Definitions
 *
 * Rounded corners for modern look
 */

/**
 *
 */
export interface BorderRadiusTokens {
  sm: number
  md: number
  lg: number
  xl: number
  /** Mint-Warm CI corner radius for containers/cards (AT-291). */
  ui: number
}

/**
 * Border radius token values
 */
export const borderRadius: BorderRadiusTokens = {
  sm: 4,
  md: 8,
  lg: 12,
  xl: 16,
  ui: 18,
}
