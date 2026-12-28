/**
 * Style Functions Export Point
 *
 * Utility functions for creating, accessing, and composing styles
 */

export type { StyleObject } from './tokenAccessors'
export {
  getColor,
  getSpacing,
  getTypography,
  getBorderRadius,
  getComponentSize,
  getShadow,
} from './tokenAccessors'

export {
  mergeStyles,
  flexCenter,
  flexSpaceBetween,
  textTruncate,
  textTruncateLines,
  fullscreen,
  disabledStyle,
} from './styleComposers'

export { createComponentStyles } from './componentStyles'
