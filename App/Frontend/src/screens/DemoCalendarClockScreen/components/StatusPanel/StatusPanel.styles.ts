/**
 * StatusPanel Component Styles
 */

import type { CSSProperties } from 'react'
import { theme } from '@shared/styles/theme'

export const panel: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: theme.spacing.md,
  padding: theme.spacing.md,
  background: theme.colors.surfaceVariant,
  border: `1px solid ${theme.colors.borderSubtle}`,
  borderRadius: theme.borderRadius.ui,
}

export const row: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: theme.spacing.xs,
}

export const value: CSSProperties = {
  margin: 0,
  fontFamily: theme.typography.fontFamilyHeading,
  color: theme.colors.textPrimary,
}

export const hint: CSSProperties = {
  color: theme.colors.textSecondary,
  fontSize: theme.typography.fontSizeSmall,
}

/** Active-simulation tag: neutral surface with the legible accent ink as border (AA in both themes). */
export const activeTag: CSSProperties = {
  color: theme.colors.textPrimary,
  background: theme.colors.surface,
  borderColor: theme.colors.accentInk,
}
