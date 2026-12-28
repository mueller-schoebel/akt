/**
 * PageContainer Component Styles
 */

import type { CSSProperties } from 'react'
import { colors, spacing } from '../../shared/styles/tokens'

export const page: CSSProperties = {
  minHeight: '100vh',
  background: colors.background,
  padding: `${spacing.lg}px ${spacing.md}px ${spacing.xxl + 56}px`,
}

export const content: CSSProperties = {
  maxWidth: 480,
  margin: '0 auto',
}
