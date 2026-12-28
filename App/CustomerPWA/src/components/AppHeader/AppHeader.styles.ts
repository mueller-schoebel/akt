/**
 * AppHeader Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const header: CSSProperties = {
  position: 'sticky',
  top: 0,
  zIndex: 5,
  display: 'flex',
  alignItems: 'baseline',
  justifyContent: 'space-between',
  gap: spacing.md,
  padding: `${spacing.sm + 4}px ${spacing.md}px ${spacing.sm + 2}px`,
  background: colors.background,
  borderBottom: `1px solid ${colors.border}`,
}

export const org: CSSProperties = {
  fontFamily: typography.fontFamilyDisplay,
  fontSize: 15,
  fontWeight: typography.fontWeightStrong,
  color: colors.primaryDark,
  lineHeight: 1.2,
  overflow: 'hidden',
  textOverflow: 'ellipsis',
  whiteSpace: 'nowrap',
}

export const trigger: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: spacing.xs,
  minWidth: 0,
  background: 'none',
  border: 'none',
  padding: 0,
  cursor: 'pointer',
  color: 'inherit',
}

export const chevron: CSSProperties = {
  flexShrink: 0,
  color: colors.textSecondary,
}

export const logoutLink: CSSProperties = {
  flexShrink: 0,
  background: 'none',
  border: 'none',
  padding: 0,
  cursor: 'pointer',
  color: colors.primary,
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightMedium,
}

export const date: CSSProperties = {
  flexShrink: 0,
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
  fontVariantNumeric: 'tabular-nums',
}

/** Hint below the header when a logout could not reach the server (#996). */
export const notice: CSSProperties = {
  margin: 0,
  padding: `${spacing.xs}px ${spacing.md}px`,
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  background: colors.background,
}
