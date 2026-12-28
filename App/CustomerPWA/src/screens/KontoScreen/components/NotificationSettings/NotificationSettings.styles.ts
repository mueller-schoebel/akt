/**
 * NotificationSettings Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../../../shared/styles/tokens'

export const hint: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
  marginTop: 0,
  marginBottom: spacing.sm,
}

export const toggleRow: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: spacing.sm,
  marginBottom: spacing.sm,
}

export const toggleLabel: CSSProperties = {
  fontSize: typography.fontSize,
  color: colors.textPrimary,
}

export const checkbox: CSSProperties = {
  width: 20,
  height: 20,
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
