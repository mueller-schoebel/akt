/**
 * Token Accessor Functions
 *
 * Type-safe helpers for accessing design tokens from the theme
 */

import { theme, type Theme } from '../theme'

/**
 * Type for style objects (React CSSProperties)
 */
export type StyleObject = React.CSSProperties

/**
 * Get a color from the theme with type safety
 * @param colorKey - Key of the color to retrieve
 * @returns The color string value
 * @example
 *   const color = getColor('primary')
 */
export function getColor(colorKey: keyof Theme['colors']): string {
  return theme.colors[colorKey]
}

/**
 * Get a spacing value from the theme with type safety
 * @param spacingKey - Key of the spacing value to retrieve
 * @returns The spacing value in pixels
 * @example
 *   const padding = getSpacing('md')
 */
export function getSpacing(spacingKey: keyof Theme['spacing']): number {
  return theme.spacing[spacingKey]
}

/**
 * Get a typography value from the theme with type safety
 * @param typographyKey - Key of the typography value to retrieve
 * @returns The typography value (number or string)
 * @example
 *   const size = getTypography('fontSizeHeading1')
 */
export function getTypography(typographyKey: keyof Theme['typography']): number | string {
  return theme.typography[typographyKey]
}

/**
 * Get a border radius value from the theme
 * @param radiusKey - Key of the border radius value to retrieve
 * @returns The border radius value in pixels
 * @example
 *   const radius = getBorderRadius('md')
 */
export function getBorderRadius(radiusKey: keyof Theme['borderRadius']): number {
  return theme.borderRadius[radiusKey]
}

/**
 * Get a component size from the theme
 * @param sizeKey - Key of the size value to retrieve
 * @returns The size value in pixels
 * @example
 *   const height = getComponentSize('buttonHeight')
 */
export function getComponentSize(sizeKey: keyof Theme['sizes']): number {
  return theme.sizes[sizeKey]
}

/**
 * Get a shadow value from the theme
 * @param shadowKey - Key of the shadow value to retrieve
 * @returns The shadow CSS value
 * @example
 *   const shadow = getShadow('md')
 */
export function getShadow(shadowKey: keyof Theme['shadows']): string {
  return theme.shadows[shadowKey]
}
