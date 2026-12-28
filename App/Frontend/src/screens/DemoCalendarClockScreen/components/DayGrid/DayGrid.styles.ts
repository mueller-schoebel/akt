/**
 * DayGrid Component Styles
 */

import type { CSSProperties } from 'react'
import { theme } from '@shared/styles/theme'

export const GRID_COLUMNS = 6

export const grid: CSSProperties = {
  display: 'grid',
  gridTemplateColumns: `repeat(${GRID_COLUMNS}, minmax(0, 1fr))`,
  gap: theme.spacing.sm,
}
