/**
 * ScreenTitle Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const wrapper: CSSProperties = {
  marginBottom: spacing.lg,
}

export const title: CSSProperties = {
  fontFamily: typography.fontFamilyDisplay,
  fontSize: typography.fontSizeHeading1,
  fontWeight: typography.fontWeightStrong,
  fontVariationSettings: '"opsz" 72',
  letterSpacing: '-0.015em',
  lineHeight: 1.1,
  color: colors.primaryDark,
  margin: 0,
}

export const subtitle: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
  marginTop: spacing.xs,
}
