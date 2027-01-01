/**
 * AccountDeletedNotice Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../shared/styles/tokens'

export const notice: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textPrimary,
  backgroundColor: colors.surfaceVariant,
  borderRadius: borderRadius.sm,
  padding: spacing.sm,
  margin: spacing.sm,
}
