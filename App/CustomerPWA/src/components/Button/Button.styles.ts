/**
 * Button Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, typography } from '../../shared/styles/tokens'

const base: CSSProperties = {
  fontFamily: typography.fontFamily,
  fontSize: typography.fontSize,
  fontWeight: typography.fontWeightStrong,
  borderRadius: borderRadius.md,
  padding: '13px 22px',
  cursor: 'pointer',
  border: '1px solid transparent',
  letterSpacing: '0.005em',
  transition: 'transform 0.1s ease, box-shadow 0.15s ease, opacity 0.15s ease',
}

export const primary: CSSProperties = {
  ...base,
  background: colors.primary,
  color: colors.textOnPrimary,
  borderColor: colors.primaryDark,
  boxShadow: elevation.raisedStrong,
}

export const secondary: CSSProperties = {
  ...base,
  background: colors.surface,
  color: colors.primary,
  borderColor: colors.border,
  boxShadow: elevation.raised,
}

export const disabled: CSSProperties = {
  opacity: 0.55,
  cursor: 'not-allowed',
  boxShadow: 'none',
}
