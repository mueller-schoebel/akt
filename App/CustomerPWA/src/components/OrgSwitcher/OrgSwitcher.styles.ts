/**
 * OrgSwitcher Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing, typography } from '../../shared/styles/tokens'

// Rendered through a portal to document.body (see OrgSwitcher.tsx) so these
// escape AppHeader's own sticky/z-index-5 stacking context; z-index values
// below are compared against the whole document, so they must clear
// BottomNav's zIndex: 10.
export const backdrop: CSSProperties = {
  position: 'fixed',
  inset: 0,
  background: 'rgba(14, 31, 31, 0.42)',
  zIndex: 11,
}

export const sheet: CSSProperties = {
  position: 'fixed',
  top: 52,
  left: 0,
  right: 0,
  background: colors.surface,
  borderBottom: `1px solid ${colors.border}`,
  boxShadow: elevation.overlay,
  zIndex: 12,
}

export const label: CSSProperties = {
  fontSize: typography.fontSizeSmall - 2,
  fontWeight: typography.fontWeightStrong,
  letterSpacing: '0.07em',
  textTransform: 'uppercase',
  color: colors.textSecondary,
  padding: `${spacing.sm + 2}px ${spacing.md}px ${spacing.xs}px`,
}

export const row: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: spacing.sm + 2,
  width: '100%',
  padding: `${spacing.sm + 2}px ${spacing.md}px`,
  background: 'none',
  border: 'none',
  borderTop: `1px solid ${colors.border}`,
  cursor: 'pointer',
  textAlign: 'left',
}

export const rowActive: CSSProperties = {
  ...row,
  background: colors.surfaceVariant,
}

export const badge: CSSProperties = {
  width: 25,
  height: 25,
  borderRadius: borderRadius.lg,
  background: colors.surfaceVariant,
  color: colors.primary,
  fontFamily: typography.fontFamilyDisplay,
  fontWeight: typography.fontWeightStrong,
  fontSize: 12,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  flexShrink: 0,
}

export const badgeActive: CSSProperties = {
  ...badge,
  background: colors.primary,
  color: colors.winOnPrimary,
}

export const rowText: CSSProperties = { flex: 1, minWidth: 0 }

export const rowName: CSSProperties = {
  fontSize: 13,
  fontWeight: typography.fontWeightMedium,
  color: colors.textPrimary,
  whiteSpace: 'nowrap',
  overflow: 'hidden',
  textOverflow: 'ellipsis',
}

export const rowNameActive: CSSProperties = { ...rowName, color: colors.primary }

export const rowMeta: CSSProperties = { fontSize: 11, color: colors.textSecondary }

export const check: CSSProperties = { color: colors.success, fontSize: 13, flexShrink: 0 }

export const hint: CSSProperties = {
  display: 'flex',
  gap: spacing.sm,
  alignItems: 'flex-start',
  padding: `${spacing.sm + 2}px ${spacing.md}px ${spacing.sm + 4}px`,
  borderTop: `1px solid ${colors.border}`,
  fontSize: 11,
  color: colors.textSecondary,
}
