/**
 * LegalFooter Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

export const footer: CSSProperties = {
  display: 'flex',
  justifyContent: 'center',
  alignItems: 'center',
  gap: spacing.xs,
  marginTop: spacing.xl,
  paddingTop: spacing.md,
  borderTop: `1px solid ${colors.border}`,
}

export const link: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
  textDecoration: 'none',
}

export const separator: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
}
