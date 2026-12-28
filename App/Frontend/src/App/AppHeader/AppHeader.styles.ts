import { theme } from '@shared/styles'

/** Right-hand header group: theme toggle + per-principal controls */
export const headerControls = {
  display: 'flex',
  alignItems: 'center',
  gap: `${theme.spacing.sm}px`,
} as const
