/**
 * Style Utilities Export Point
 *
 * Centralized exports for all style utilities.
 * For organized access by category, import directly from subdirectories:
 * - from './functions' - Token accessors and style composition utilities
 * - from './globals' - Global styles and injection
 * - from './theme' - Theme composition
 */

import { theme, type Theme } from './theme'

// Re-export all functions from functions/ directory
export * from './functions'

// Re-export all globals from globals/ directory
export * from './globals'

// Re-export theme
export { theme }
export type { Theme }
