/**
 * FormField Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing, typography } from '../../shared/styles/tokens'

export const field: CSSProperties = {
  display: 'block',
  marginBottom: spacing.md,
}

export const label: CSSProperties = {
  display: 'block',
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightMedium,
  color: colors.textSecondary,
  marginBottom: spacing.xs + 2,
}

export const input: CSSProperties = {
  display: 'block',
  width: '100%',
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  background: colors.surfaceVariant,
  border: `1px solid ${colors.border}`,
  borderRadius: borderRadius.md,
  boxShadow: elevation.recessed,
  padding: '12px 14px',
}
