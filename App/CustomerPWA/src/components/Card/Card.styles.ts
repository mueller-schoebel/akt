/**
 * Card Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing } from '../../shared/styles/tokens'

export const card: CSSProperties = {
  background: colors.surface,
  border: `1px solid ${colors.border}`,
  borderRadius: borderRadius.md,
  padding: spacing.lg,
  marginBottom: spacing.md,
  boxShadow: elevation.raised,
}
