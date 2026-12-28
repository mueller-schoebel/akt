/**
 * DeliveryPreference Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../../../shared/styles/tokens'

export const hint: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
  marginTop: 0,
  marginBottom: spacing.sm,
}

export const label: CSSProperties = {
  display: 'block',
  marginBottom: spacing.sm,
}

export const labelText: CSSProperties = {
  display: 'block',
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightStrong,
  color: colors.textSecondary,
  marginBottom: spacing.xs,
}

export const select: CSSProperties = {
  display: 'block',
  width: '100%',
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  background: colors.surface,
  border: `1.5px solid ${colors.border}`,
  borderRadius: borderRadius.lg,
  padding: '12px 14px',
}

export const savedNotice: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.success,
  marginTop: spacing.sm,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginTop: spacing.sm,
}
