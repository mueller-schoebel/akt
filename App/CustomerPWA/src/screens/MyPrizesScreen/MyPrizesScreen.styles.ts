/**
 * MyPrizesScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../shared/styles/tokens'

export const title: CSSProperties = {
  fontSize: typography.fontSizeHeading2,
  fontWeight: typography.fontWeightStrong,
  color: colors.textPrimary,
  marginBottom: spacing.lg,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginBottom: spacing.md,
}

export const body: CSSProperties = {
  color: colors.textSecondary,
  marginBottom: spacing.md,
}

export const link: CSSProperties = {
  color: colors.primary,
  fontWeight: typography.fontWeightMedium,
}

export const yearPillRow: CSSProperties = {
  display: 'flex',
  gap: spacing.sm,
}

export const yearPill: CSSProperties = {
  flex: 1,
  border: `1.5px solid ${colors.border}`,
  borderRadius: borderRadius.lg,
  padding: '10px 0',
  background: colors.surface,
  color: colors.textPrimary,
  fontSize: typography.fontSize,
  fontWeight: typography.fontWeightStrong,
  cursor: 'pointer',
  textAlign: 'center',
}

export const yearPillActive: CSSProperties = {
  ...yearPill,
  border: `1.5px solid ${colors.primary}`,
  background: colors.primary,
  color: colors.surface,
  boxShadow: `0 3px 10px ${colors.primary}40`,
}

export const scanButton: CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: spacing.sm,
  marginBottom: spacing.md,
}
