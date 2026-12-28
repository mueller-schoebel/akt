/**
 * BottomNav Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const nav: CSSProperties = {
  position: 'fixed',
  bottom: 0,
  left: 0,
  right: 0,
  display: 'flex',
  background: colors.surface,
  borderTop: `1px solid ${colors.border}`,
  zIndex: 10,
}

export const tab: CSSProperties = {
  flex: 1,
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'center',
  gap: 3,
  padding: `${spacing.sm + 1}px 0 ${spacing.sm + 3}px`,
  textDecoration: 'none',
  color: colors.textSecondary,
  fontSize: typography.fontSizeSmall - 1,
  fontWeight: typography.fontWeightMedium,
}

export const tabActive: CSSProperties = {
  ...tab,
  color: colors.primary,
  fontWeight: typography.fontWeightStrong,
}
