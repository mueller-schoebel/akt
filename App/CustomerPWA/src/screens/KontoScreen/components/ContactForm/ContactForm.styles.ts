/**
 * ContactForm Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../../../shared/styles/tokens'

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginBottom: spacing.sm,
}

export const savedNotice: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.success,
  marginTop: spacing.sm,
}
