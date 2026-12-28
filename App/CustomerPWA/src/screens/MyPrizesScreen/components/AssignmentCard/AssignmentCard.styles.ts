/**
 * AssignmentCard Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../../../shared/styles/tokens'

export const orgLabel: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightStrong,
  color: colors.textSecondary,
  textTransform: 'uppercase',
  letterSpacing: '0.04em',
  margin: 0,
  marginBottom: spacing.xs,
}

export const itemName: CSSProperties = {
  fontSize: typography.fontSizeHeading2,
  fontWeight: typography.fontWeightStrong,
  color: colors.textPrimary,
  margin: 0,
  marginBottom: spacing.xs,
}

export const meta: CSSProperties = {
  fontSize: typography.fontSize,
  color: colors.textSecondary,
  margin: 0,
  marginBottom: spacing.sm,
}

const statusBase: CSSProperties = {
  display: 'inline-block',
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightStrong,
  borderRadius: borderRadius.sm,
  padding: '4px 14px',
  marginBottom: spacing.lg,
}

export const statusOffen: CSSProperties = {
  ...statusBase,
  background: colors.warningSurface,
  color: colors.warning,
}

export const statusVerteilt: CSSProperties = {
  ...statusBase,
  background: colors.successSurface,
  color: colors.success,
}

export const statusProblem: CSSProperties = {
  ...statusBase,
  background: colors.errorSurface,
  color: colors.error,
}

export const label: CSSProperties = {
  display: 'block',
  marginBottom: spacing.sm,
}

export const labelText: CSSProperties = {
  display: 'block',
  fontSize: typography.fontSizeSmall,
  fontWeight: typography.fontWeightStrong,
  color: colors.textSecondary,
  marginBottom: spacing.xs,
}

export const select: CSSProperties = {
  display: 'block',
  width: '100%',
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  background: colors.surface,
  border: `1.5px solid ${colors.border}`,
  borderRadius: borderRadius.lg,
  padding: '12px 14px',
}

export const hint: CSSProperties = {
  fontSize: typography.fontSizeSmall,
  color: colors.textSecondary,
  marginTop: 0,
  marginBottom: spacing.sm,
}

export const modalBody: CSSProperties = {
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  marginBottom: spacing.lg,
}

export const modalActions: CSSProperties = {
  display: 'flex',
  justifyContent: 'flex-end',
  gap: spacing.sm,
}
