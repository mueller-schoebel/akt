/**
 * KontoScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const body: CSSProperties = {
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  marginBottom: spacing.lg,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginBottom: spacing.sm,
}
