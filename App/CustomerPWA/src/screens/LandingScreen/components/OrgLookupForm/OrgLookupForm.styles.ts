/**
 * OrgLookupForm Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../../../shared/styles/tokens'

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
  marginTop: spacing.sm,
  marginBottom: 0,
}

export const submitButton: CSSProperties = {
  width: '100%',
  marginTop: spacing.sm,
}
