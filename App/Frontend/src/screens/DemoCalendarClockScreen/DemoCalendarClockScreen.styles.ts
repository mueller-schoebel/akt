/**
 * DemoCalendarClockScreen Component Styles
 */

import type { CSSProperties } from 'react'
import { theme } from '@shared/styles/theme'

export const description: CSSProperties = {
  display: 'block',
  marginBottom: theme.spacing.lg,
}

export const alert: CSSProperties = {
  marginBottom: theme.spacing.lg,
}

export const gridLabel: CSSProperties = {
  display: 'block',
  marginBottom: theme.spacing.sm,
}

export const legend: CSSProperties = {
  display: 'block',
  marginTop: theme.spacing.sm,
  fontSize: theme.typography.fontSizeSmall,
}
