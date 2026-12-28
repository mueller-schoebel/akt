/**
 * Shadow Token Definitions
 *
 * Shadows for depth and elevation
 */

/**
 *
 */
export interface ShadowTokens {
  sm: string
  md: string
  lg: string
  /** Large floating panel (auth card). */
  panel: string
}

/**
 * Shadow token values
 */
export const shadows: ShadowTokens = {
  sm: '0 1px 3px rgba(0, 0, 0, 0.1)',
  md: '0 4px 12px rgba(30, 60, 114, 0.2)',
  lg: '0 8px 24px rgba(0, 0, 0, 0.15)',
  panel: '0 20px 60px rgba(0, 0, 0, 0.08)',
}
