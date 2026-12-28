/**
 * LandingScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../shared/styles/tokens'

export const title: CSSProperties = {
  fontSize: typography.fontSizeHeading2,
  fontWeight: typography.fontWeightStrong,
  color: colors.textPrimary,
  marginBottom: spacing.lg,
}

export const body: CSSProperties = {
  color: colors.textSecondary,
  marginBottom: spacing.md,
}

export const link: CSSProperties = {
  display: 'inline-block',
  color: colors.primary,
  fontWeight: typography.fontWeightMedium,
}

export const orgList: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: spacing.sm,
}

export const orgRow: CSSProperties = {
  display: 'block',
  padding: spacing.md,
  borderRadius: borderRadius.lg,
  border: `1px solid ${colors.border}`,
  color: colors.textPrimary,
  fontWeight: typography.fontWeightMedium,
}
