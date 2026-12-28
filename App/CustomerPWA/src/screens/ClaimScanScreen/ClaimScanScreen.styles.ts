/**
 * ClaimScanScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const body: CSSProperties = {
  color: colors.textSecondary,
  marginBottom: spacing.md,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginTop: spacing.md,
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
