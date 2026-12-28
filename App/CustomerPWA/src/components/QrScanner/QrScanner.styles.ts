/**
 * QrScanner Component Styles
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, spacing, typography } from '../../shared/styles/tokens'

export const wrapper: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: spacing.md,
}

export const viewport: CSSProperties = {
  position: 'relative',
  width: '100%',
  aspectRatio: '1 / 1',
  overflow: 'hidden',
  borderRadius: borderRadius.lg,
  background: colors.primaryDark,
}

export const video: CSSProperties = {
  width: '100%',
  height: '100%',
  objectFit: 'cover',
  display: 'block',
}

// Sighting frame: a transparent square whose huge outer shadow dims the
// rest of the preview, so it's obvious where to hold the ticket.
export const frame: CSSProperties = {
  position: 'absolute',
  inset: '18%',
  border: `3px solid ${colors.winOnPrimary}`,
  borderRadius: borderRadius.lg,
  boxShadow: '0 0 0 999px rgba(12, 48, 42, 0.45)',
  pointerEvents: 'none',
}

export const hint: CSSProperties = {
  color: colors.textSecondary,
  fontSize: typography.fontSizeSmall,
  textAlign: 'center',
}

export const alert: CSSProperties = {
  color: colors.error,
  fontSize: typography.fontSizeSmall,
}
