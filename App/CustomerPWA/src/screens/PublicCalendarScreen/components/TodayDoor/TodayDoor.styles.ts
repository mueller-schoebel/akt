/**
 * TodayDoor Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing, typography } from '../../../../shared/styles/tokens'

export const hero: CSSProperties = {
  position: 'relative',
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'flex-start',
  width: '100%',
  overflow: 'hidden',
  textAlign: 'left',
  padding: `${spacing.md}px ${spacing.md}px ${spacing.md + 2}px ${spacing.lg}px`,
  marginBottom: spacing.xl,
  background: colors.primary,
  color: colors.textOnPrimary,
  border: `1px solid ${colors.primaryDark}`,
  borderRadius: borderRadius.lg,
  boxShadow: `0 0 0 1.5px ${colors.win}, 3px 5px 0 rgba(12, 48, 42, 0.22)`,
  cursor: 'pointer',
}

export const heroLoading: CSSProperties = {
  position: 'relative',
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'center',
  justifyContent: 'center',
  width: '100%',
  minHeight: 180,
  overflow: 'hidden',
  textAlign: 'center',
  padding: `${spacing.lg}px ${spacing.md}px`,
  marginBottom: spacing.xl,
  background: colors.primary,
  color: colors.textOnPrimary,
  border: `1px solid ${colors.primaryDark}`,
  borderRadius: borderRadius.lg,
  boxShadow: `0 0 0 1.5px ${colors.win}, 3px 5px 0 rgba(12, 48, 42, 0.22)`,
}

export const fold: CSSProperties = {
  position: 'absolute',
  left: 0,
  top: 0,
  bottom: 0,
  width: 12,
  background: elevation.foldEdgeOnPrimary,
  borderRight: '1px dashed rgba(250, 246, 238, 0.22)',
  pointerEvents: 'none',
}

export const label: CSSProperties = {
  fontFamily: typography.fontFamily,
  fontSize: 10,
  fontWeight: typography.fontWeightStrong,
  letterSpacing: '0.2em',
  textTransform: 'uppercase',
  color: colors.winOnPrimary,
}

export const day: CSSProperties = {
  fontFamily: typography.fontFamilyDisplay,
  fontVariationSettings: '"opsz" 144',
  fontSize: 64,
  fontWeight: typography.fontWeightMedium,
  lineHeight: 0.95,
  letterSpacing: '0.01em',
}

export const sub: CSSProperties = {
  fontFamily: typography.fontFamily,
  fontSize: typography.fontSizeSmall,
  color: 'rgba(250, 246, 238, 0.82)',
  marginTop: spacing.xs + 2,
}

export const hit: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: spacing.xs + 3,
  alignSelf: 'stretch',
  marginTop: spacing.md - 2,
  paddingTop: spacing.sm + 2,
  borderTop: '1px solid rgba(250, 246, 238, 0.2)',
  fontFamily: typography.fontFamily,
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightStrong,
  color: colors.winOnPrimary,
}

export const notStarted: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  padding: `${spacing.xl}px ${spacing.md}px`,
  marginBottom: spacing.xl,
  background: colors.surface,
  border: `1px dashed ${colors.border}`,
  borderRadius: borderRadius.lg,
}

export const notStartedText: CSSProperties = {
  fontFamily: typography.fontFamilyDisplay,
  fontVariationSettings: '"opsz" 36',
  fontSize: typography.fontSizeHeading3,
  color: colors.textSecondary,
  textAlign: 'center',
}
