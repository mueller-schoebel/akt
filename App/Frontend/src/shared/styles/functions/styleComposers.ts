/**
 * Style Composition Utilities
 *
 * Helper functions for creating and combining styles
 */

import type { StyleObject } from './tokenAccessors'

/**
 * Merge multiple style objects together
 * @param styles - Style objects to merge
 * @returns Merged style object
 * @example
 *   const combined = mergeStyles(base, conditional)
 */
export function mergeStyles(...styles: (StyleObject | undefined | null | false)[]): StyleObject {
  const result: StyleObject = {}

  for (const style of styles) {
    if (style && typeof style === 'object') {
      Object.assign(result, style)
    }
  }

  return result
}

/**
 * Create a centered flexbox layout
 * @param direction - Flex direction (row or column)
 * @returns Flexbox style object with centering
 * @example
 *   const style = flexCenter() // displays flex, centered
 */
export function flexCenter(direction: 'row' | 'column' = 'row'): StyleObject {
  return {
    display: 'flex',
    flexDirection: direction,
    alignItems: 'center',
    justifyContent: 'center',
  }
}

/**
 * Create flexbox with space-between
 * @param direction - Flex direction (row or column)
 * @returns Flexbox style object with space-between alignment
 * @example
 *   const style = flexSpaceBetween() // displays flex, space-between
 */
export function flexSpaceBetween(direction: 'row' | 'column' = 'row'): StyleObject {
  return {
    display: 'flex',
    flexDirection: direction,
    alignItems: 'center',
    justifyContent: 'space-between',
  }
}

/**
 * Truncate text to single line with ellipsis
 * @returns Style object for single-line truncation
 * @example
 *   const style = textTruncate()
 */
export function textTruncate(): StyleObject {
  return {
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  }
}

/**
 * Truncate text to specified number of lines
 * @param lines - Number of lines to display before truncation
 * @returns Style object for multi-line truncation
 * @example
 *   const style = textTruncateLines(3)
 */
export function textTruncateLines(lines: number): StyleObject {
  return {
    display: '-webkit-box',
    WebkitLineClamp: lines,
    WebkitBoxOrient: 'vertical',
    overflow: 'hidden',
  }
}

/**
 * Create a full-screen container
 * @returns Style object for fullscreen positioning
 * @example
 *   const style = fullscreen()
 */
export function fullscreen(): StyleObject {
  return {
    position: 'absolute',
    top: 0,
    left: 0,
    width: '100%',
    height: '100%',
  }
}

/**
 * Create a disabled state style
 * @returns Style object for disabled element appearance
 * @example
 *   const style = disabledStyle()
 */
export function disabledStyle(): StyleObject {
  return {
    opacity: 0.6,
    cursor: 'not-allowed',
    pointerEvents: 'none',
  }
}
