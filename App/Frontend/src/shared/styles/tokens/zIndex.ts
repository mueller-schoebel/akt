/**
 * Z-Index Token Definitions
 *
 * Stacking order for layering components
 */

/**
 *
 */
export interface ZIndexTokens {
  base: number
  dropdown: number
  sticky: number
  fixed: number
  modal: number
  toast: number
  tooltip: number
}

/**
 * Z-Index token values
 */
export const zIndex: ZIndexTokens = {
  base: 0,
  dropdown: 100,
  sticky: 200,
  fixed: 300,
  modal: 500,
  toast: 1000,
  tooltip: 1100,
}
