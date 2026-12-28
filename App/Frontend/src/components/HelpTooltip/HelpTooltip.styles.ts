/**
 * HelpTooltip Component Styles (theme tokens only).
 */

import type { CSSProperties } from 'react'
import { theme } from '@shared/styles/theme'

/** Standalone info-icon trigger: a plain, tappable button without antd chrome. */
export const trigger: CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  minWidth: 24,
  minHeight: 24,
  padding: 0,
  border: 'none',
  background: 'transparent',
  cursor: 'help',
  color: theme.colors.textSecondary,
  borderRadius: theme.borderRadius.sm,
}

/** Keyboard focus ring: max-contrast text token, readable on both light and dark surfaces. */
export const focusRing: CSSProperties = {
  outline: `3px solid ${theme.colors.textPrimary}`,
  outlineOffset: 2,
}

/** Visually hidden but still read by screen readers (carries the aria-describedby text). */
export const visuallyHidden: CSSProperties = {
  position: 'absolute',
  width: 1,
  height: 1,
  margin: -1,
  padding: 0,
  overflow: 'hidden',
  clip: 'rect(0, 0, 0, 0)',
  whiteSpace: 'nowrap',
  border: 0,
}
