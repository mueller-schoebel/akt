/**
 * DangerZone Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography, borderRadius } from '../../../../shared/styles/tokens'

export const container: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: spacing.sm,
}

export const dangerButton: CSSProperties = {
  color: colors.error,
  borderColor: colors.error,
}

export const modalBody: CSSProperties = {
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  marginBottom: spacing.lg,
}

export const modalActions: CSSProperties = {
  display: 'flex',
  justifyContent: 'flex-end',
  gap: spacing.sm,
}

export const notice: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textPrimary,
  backgroundColor: colors.surfaceVariant,
  borderRadius: borderRadius.sm,
  padding: spacing.sm,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
}
