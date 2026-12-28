/**
 * EntityCardList Component Styles
 */

import { theme } from '@shared/styles'

export const container = {
  width: '100%',
} as const

export const card = {
  cursor: 'pointer',
} as const

export const expandedBody = {
  marginTop: `${theme.spacing.sm}px`,
  paddingTop: `${theme.spacing.sm}px`,
  borderTop: `1px solid ${theme.colors.borderSubtle}`,
  display: 'flex',
  flexDirection: 'column' as const,
  gap: `${theme.spacing.sm}px`,
  cursor: 'default',
} as const

export const actionsRow = {
  marginTop: `${theme.spacing.xs}px`,
} as const
