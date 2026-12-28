/**
 * ClaimScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../shared/styles/tokens'

export const title: CSSProperties = {
  fontSize: typography.fontSizeHeading2,
  fontWeight: typography.fontWeightStrong,
  color: colors.textPrimary,
  marginBottom: spacing.md,
}

export const body: CSSProperties = {
  color: colors.textSecondary,
  marginBottom: spacing.md,
}

export const success: CSSProperties = {
  color: colors.success,
  fontWeight: typography.fontWeightStrong,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
}

export const linkRow: CSSProperties = {
  display: 'flex',
  gap: spacing.md,
  marginTop: spacing.md,
}

export const link: CSSProperties = {
  color: colors.primary,
  fontWeight: typography.fontWeightMedium,
}

export const label: CSSProperties = {
  display: 'block',
  marginBottom: spacing.md,
}

export const labelText: CSSProperties = {
  display: 'block',
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightStrong,
  color: colors.textSecondary,
  marginBottom: spacing.xs,
}

export const input: CSSProperties = {
  display: 'block',
  width: '100%',
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  background: colors.surface,
  border: `1.5px solid ${colors.border}`,
  borderRadius: borderRadius.lg,
  padding: '14px 16px',
}
