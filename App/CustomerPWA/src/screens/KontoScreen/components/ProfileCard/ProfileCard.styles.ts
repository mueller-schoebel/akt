/**
 * ProfileCard Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../../../shared/styles/tokens'

export const profileCard: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  flexWrap: 'wrap',
  gap: spacing.md,
  padding: `${spacing.md}px ${spacing.md + 2}px`,
  marginBottom: spacing.lg,
}

export const profileInfo: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: spacing.md,
  minWidth: 0,
}

export const avatar: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  width: 44,
  height: 44,
  borderRadius: '50%',
  background: colors.surfaceVariant,
  color: colors.primary,
  fontFamily: typography.fontFamily,
  fontWeight: typography.fontWeightStrong,
  fontSize: typography.fontSize,
  flexShrink: 0,
  border: `1px solid ${colors.border}`,
}

export const profileDetails: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: 2,
  minWidth: 0,
}

export const profileName: CSSProperties = {
  fontFamily: typography.fontFamily,
  fontSize: typography.fontSize,
  fontWeight: typography.fontWeightStrong,
  color: colors.textPrimary,
  overflow: 'hidden',
  textOverflow: 'ellipsis',
  whiteSpace: 'nowrap',
}

export const profileSub: CSSProperties = {
  fontFamily: typography.fontFamily,
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
  overflow: 'hidden',
  textOverflow: 'ellipsis',
  whiteSpace: 'nowrap',
}

export const profileBadge: CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: 5,
  fontSize: 12,
  fontWeight: typography.fontWeightMedium,
  color: colors.primary,
}

export const statusDot: CSSProperties = {
  width: 6,
  height: 6,
  borderRadius: '50%',
  background: colors.primary,
}

export const profileLogoutButton: CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: spacing.xs + 2,
  padding: `${spacing.xs + 2}px ${spacing.md}px`,
  fontSize: typography.fontSizeSmall,
  flexShrink: 0,
}
