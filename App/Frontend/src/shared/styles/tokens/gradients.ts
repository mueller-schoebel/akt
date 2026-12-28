/**
 * Gradient Token Definitions
 *
 * Gradients for visual interest — derived from the color tokens (AT-129)
 * rather than hardcoded hex, so they stay in sync with the brand palette.
 */

import { cssColors as colors } from './colorVars'

/**
 *
 */
export interface GradientTokens {
  header: string
  background: string
}

/**
 * Gradient token values
 */
export const gradients: GradientTokens = {
  header: `linear-gradient(135deg, ${colors.primary} 0%, ${colors.primaryLight} 100%)`,
  background: `linear-gradient(135deg, ${colors.background} 0%, ${colors.surfaceVariant} 100%)`,
}
