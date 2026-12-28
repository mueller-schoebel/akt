/**
 * Shared Styles Module
 *
 * Central export point for all design system tokens and styling utilities.
 *
 * ## Import Patterns
 *
 * ### Main API (everything)
 * ```tsx
 * import { theme, getColor, getSpacing, flexCenter } from '@/shared/styles'
 * ```
 *
 * ### By Category
 * ```tsx
 * // Theme composition and Ant Design integration
 * import { theme, createAntDesignTheme, type Theme } from '@/shared/styles/theme'
 *
 * // Token accessors and style functions
 * import { getColor, getSpacing, mergeStyles, flexCenter } from '@/shared/styles/functions'
 *
 * // Global CSS setup
 * import { injectGlobalStyles, globalStyles } from '@/shared/styles/globals'
 *
 * // Design tokens (foundation)
 * import { colors, spacing, typography } from '@/shared/styles/tokens'
 * ```
 *
 * ## Directory Structure
 *
 * - **theme.ts** - Theme composition (main entry point)
 * - **tokens/** - Design system foundation (colors, spacing, typography, etc.)
 * - **functions/** - Style utilities (accessors, composers, factories)
 * - **globals/** - Global CSS setup and injection
 */

export { theme, createAntDesignTheme, type Theme } from './theme'

export {
  // Token accessors
  getColor,
  getSpacing,
  getTypography,
  getBorderRadius,
  getComponentSize,
  getShadow,
  // Style composers
  mergeStyles,
  flexCenter,
  flexSpaceBetween,
  textTruncate,
  textTruncateLines,
  fullscreen,
  disabledStyle,
  // Component styles
  createComponentStyles,
  type StyleObject,
  // Global styles
  globalStyles,
  injectGlobalStyles,
} from './utilities'
