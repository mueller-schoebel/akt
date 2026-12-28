/**
 * Section Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const section: CSSProperties = {
  marginBottom: spacing.xl,
}

export const label: CSSProperties = {
  fontFamily: typography.fontFamilyDisplay,
  fontSize: typography.fontSizeHeading3,
  fontWeight: typography.fontWeightStrong,
  fontVariationSettings: '"opsz" 24',
  color: colors.primaryDark,
  margin: 0,
  marginBottom: spacing.md,
  paddingBottom: spacing.sm,
  borderBottom: `1px solid ${colors.border}`,
}
