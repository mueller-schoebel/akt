/**
 * DayCell Component Styles
 */

import type { CSSProperties } from 'react'
import { theme } from '@shared/styles/theme'

export const cell: CSSProperties = {
  width: '100%',
  minHeight: 48,
  fontWeight: theme.typography.fontWeightStrong,
}

/** Outline marking the real calendar day without competing with the selected fill. */
export const realToday: CSSProperties = {
  borderStyle: 'dashed',
  borderWidth: 2,
  borderColor: theme.colors.accentInk,
}

/** Keyboard focus ring: max-contrast text token, readable on both light and dark surfaces. */
export const focusRing: CSSProperties = {
  outline: `3px solid ${theme.colors.textPrimary}`,
  outlineOffset: 2,
}
