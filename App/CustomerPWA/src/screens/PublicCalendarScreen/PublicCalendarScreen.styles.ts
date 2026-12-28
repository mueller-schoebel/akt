/**
 * PublicCalendarScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const watchedList: CSSProperties = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: spacing.sm + 2,
  listStyle: 'none',
  padding: 0,
  margin: `${spacing.md}px 0 0`,
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSize,
  fontWeight: typography.fontWeightMedium,
  marginBottom: spacing.md,
}

export const loading: CSSProperties = {
  color: colors.textSecondary,
  marginBottom: spacing.md,
}
