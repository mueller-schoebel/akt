/**
 * LoginScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const title: CSSProperties = {
  fontSize: typography.fontSizeHeading1,
  fontWeight: typography.fontWeightStrong,
  color: colors.textPrimary,
  marginBottom: spacing.xl,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginTop: spacing.sm,
  marginBottom: 0,
}

export const link: CSSProperties = {
  display: 'inline-block',
  marginTop: spacing.md,
  color: colors.primary,
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightMedium,
}

export const submitButton: CSSProperties = {
  width: '100%',
  marginTop: spacing.sm,
}
