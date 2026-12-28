/**
 * YearMetadataManager Component Styles
 *
 * Colocated styles for the YearMetadataManager component.
 */

import { theme } from '@shared/styles'

/**
 * Main container - full-width to match the draw card below it
 */
export const container = {
  width: '100%',
} as const

/**
 * Secondary text - smaller font size
 */
export const secondaryText = {
  fontSize: '12px',
} as const

/**
 * Paragraph with bottom margin spacing
 */
export const paragraphWithMargin = {
  marginBottom: 8,
} as const

/**
 * Unordered list - no bottom margin, standard left padding
 */
export const unorderedList = {
  marginBottom: 0,
  paddingLeft: 20,
} as const

/**
 * Card section wrapper - bottom margin for spacing
 */
export const cardSection = {
  marginBottom: 24,
} as const

/**
 * Empty state container - centered with padding
 */
export const emptyState = {
  textAlign: 'center' as const,
  padding: '40px 0',
} as const

/**
 * Empty state message - top margin for spacing
 */
export const emptyStateMessage = {
  marginTop: 16,
} as const

/**
 * Form row - bottom margin for spacing
 */
export const formRow = {
  marginBottom: 24,
} as const

/**
 * Full-width input field
 */
export const fullWidthField = {
  width: '100%',
} as const

/**
 * Compact number input field width
 */
export const compactNumberField = {
  width: 200,
} as const

/**
 * Info icon next to the card title, hover-triggers the explanation popover
 */
export const infoIcon = {
  color: theme.colors.textMuted,
  cursor: 'pointer',
} as const

/**
 * Info popover content - constrained width for readability
 */
export const infoPopoverContent = {
  maxWidth: 320,
} as const
