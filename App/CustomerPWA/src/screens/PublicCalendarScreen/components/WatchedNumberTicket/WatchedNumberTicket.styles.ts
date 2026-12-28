/**
 * WatchedNumberTicket Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing, typography } from '../../../../shared/styles/tokens'

export const ticket: CSSProperties = {
  display: 'inline-flex',
  alignItems: 'stretch',
  background: colors.surface,
  border: `1px solid ${colors.border}`,
  borderRadius: borderRadius.md,
  boxShadow: elevation.raised,
  overflow: 'hidden',
}

export const spine: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  background: colors.primary,
  color: colors.textOnPrimary,
  padding: `${spacing.sm + 2}px 3px`,
  fontSize: 9,
  fontWeight: typography.fontWeightStrong,
  letterSpacing: '0.14em',
  textTransform: 'uppercase',
  writingMode: 'vertical-rl',
  transform: 'rotate(180deg)',
}

/** The tear line between spine and stub. */
export const perforation: CSSProperties = {
  width: 3,
  backgroundColor: colors.border,
  backgroundImage: `radial-gradient(circle at 50% 3px, ${colors.surface} 1.6px, transparent 1.7px)`,
  backgroundSize: '3px 8px',
}

export const number: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  padding: `${spacing.sm}px ${spacing.sm}px ${spacing.sm}px ${spacing.md - 2}px`,
  fontFamily: typography.fontFamilyDisplay,
  fontVariationSettings: '"opsz" 72',
  fontSize: 26,
  fontWeight: typography.fontWeightMedium,
  lineHeight: 1,
  letterSpacing: '0.03em',
  fontVariantNumeric: 'tabular-nums',
  color: colors.primaryDark,
}

export const remove: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  width: 30,
  border: 'none',
  borderLeft: `1px solid ${colors.border}`,
  background: 'transparent',
  color: colors.textSecondary,
  cursor: 'pointer',
}
