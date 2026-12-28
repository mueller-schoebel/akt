/**
 * PendingChangeNotice Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../../../shared/styles/tokens'

export const container: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'flex-start',
  gap: spacing.xs,
  marginTop: spacing.sm,
  padding: spacing.sm,
  borderRadius: borderRadius.sm,
  background: colors.warningSurface,
}

export const title: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightStrong,
  color: colors.warning,
  margin: 0,
}

export const detail: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textPrimary,
  margin: 0,
}
