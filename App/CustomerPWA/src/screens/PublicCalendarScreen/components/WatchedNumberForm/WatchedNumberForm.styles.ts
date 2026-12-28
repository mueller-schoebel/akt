/**
 * WatchedNumberForm Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing, typography } from '../../../../shared/styles/tokens'

export const form: CSSProperties = {
  display: 'flex',
  alignItems: 'stretch',
  gap: spacing.sm,
}

export const label: CSSProperties = {
  display: 'block',
  flex: 1,
}

/**
 * The visible section heading above this form already reads "Gewinnnummer
 * beobachten", so repeating it as a field label just said the same thing
 * twice on screen. The label stays in the DOM for assistive tech and is
 * clipped visually instead of removed.
 */
export const labelText: CSSProperties = {
  position: 'absolute',
  width: 1,
  height: 1,
  padding: 0,
  margin: -1,
  overflow: 'hidden',
  clip: 'rect(0, 0, 0, 0)',
  whiteSpace: 'nowrap',
  border: 0,
}

export const input: CSSProperties = {
  display: 'block',
  width: '100%',
  height: '100%',
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  background: colors.surfaceVariant,
  border: `1px solid ${colors.border}`,
  borderRadius: borderRadius.md,
  boxShadow: elevation.recessed,
  padding: '12px 14px',
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightMedium,
  marginTop: spacing.sm,
}
