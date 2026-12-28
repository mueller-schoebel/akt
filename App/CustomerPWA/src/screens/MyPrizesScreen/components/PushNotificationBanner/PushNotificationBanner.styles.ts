/**
 * PushNotificationBanner Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../../../shared/styles/tokens'

export const banner: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: spacing.md,
  background: colors.surfaceVariant,
  border: `1px solid ${colors.border}`,
  borderRadius: borderRadius.lg,
  padding: spacing.md,
  marginBottom: spacing.md,
}

export const prompt: CSSProperties = {
  margin: 0,
  fontSize: typography.fontSizeSmall,
  color: colors.textPrimary,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginTop: spacing.sm,
  flexBasis: '100%',
}
