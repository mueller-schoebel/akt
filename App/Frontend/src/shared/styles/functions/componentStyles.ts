/**
 * Component Style Factory
 *
 * Type-safe component styles creation
 */

import type { StyleObject } from './tokenAccessors'

/**
 * Type-safe component styles factory
 * Use when creating component-specific style objects
 * @param styles - Object mapping style names to style objects
 * @returns The same styles object, validated and type-safe
 * @example
 *   const styles = createComponentStyles({
 *     container: {
 *       padding: 16,
 *       backgroundColor: getColor('surface'),
 *     },
 *     header: {
 *       fontSize: 24,
 *       fontWeight: 600,
 *     },
 *   })
 */
export function createComponentStyles<T extends Record<string, StyleObject>>(styles: T): T {
  // Validate that all values are style objects
  Object.entries(styles).forEach(([key, value]) => {
    if (typeof value !== 'object' || value === null) {
      console.warn(`createComponentStyles: Invalid style for key "${key}" - must be an object`)
    }
  })
  return styles
}
