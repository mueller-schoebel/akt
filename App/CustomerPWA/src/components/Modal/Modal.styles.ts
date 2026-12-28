/**
 * Modal Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing, typography } from '../../shared/styles/tokens'

export const backdrop: CSSProperties = {
  position: 'fixed',
  inset: 0,
  background: 'rgba(12, 48, 42, 0.45)',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  padding: spacing.lg,
  zIndex: 20,
}

export const dialog: CSSProperties = {
  width: '100%',
  maxWidth: 420,
  maxHeight: '80vh',
  overflowY: 'auto',
  background: colors.surface,
  border: `1px solid ${colors.border}`,
  borderRadius: borderRadius.md,
  padding: spacing.lg,
  boxShadow: elevation.overlay,
}

export const header: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: spacing.md,
  marginBottom: spacing.md,
  paddingBottom: spacing.sm,
  borderBottom: `1px solid ${colors.border}`,
}

export const title: CSSProperties = {
  fontFamily: typography.fontFamilyDisplay,
  fontSize: typography.fontSizeHeading2,
  fontWeight: typography.fontWeightStrong,
  fontVariationSettings: '"opsz" 36',
  color: colors.primaryDark,
  margin: 0,
}

export const closeButton: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  flexShrink: 0,
  width: 30,
  height: 30,
  borderRadius: borderRadius.sm,
  border: `1px solid ${colors.border}`,
  background: colors.surfaceVariant,
  color: colors.textSecondary,
  cursor: 'pointer',
}
