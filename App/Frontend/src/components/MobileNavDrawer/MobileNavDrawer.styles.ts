/**
 * MobileNavDrawer Component Styles
 *
 * Colocated styles for the mobile nav drawer. Uses the same dark brand
 * background as the app header (theme.gradients.header) so the reused
 * YearSelector's white-on-dark text styling still reads correctly here.
 */

import { theme } from '@shared/styles'

export const drawerBody = {
  background: theme.gradients.header,
  color: theme.colors.textOnDark,
  padding: 0,
  display: 'flex',
  flexDirection: 'column' as const,
  height: '100%',
} as const

export const header = {
  padding: `${theme.spacing.md}px ${theme.spacing.lg}px`,
} as const

export const brand = {
  fontWeight: theme.typography.fontWeightStrong,
  fontSize: `${theme.typography.fontSizeHeading3}px`,
  color: theme.colors.textOnDark,
  // Long single-word title must wrap instead of being clipped at the drawer edge
  overflowWrap: 'anywhere' as const,
  lineHeight: 1.3,
} as const

export const username = {
  color: theme.colors.textOnDarkRegular,
  fontSize: '14px',
  marginTop: `${theme.spacing.xs}px`,
  display: 'block',
} as const

export const yearRow = {
  padding: `${theme.spacing.sm}px ${theme.spacing.lg}px`,
  background: theme.colors.surfaceOnDarkSubtle,
} as const

export const divider = {
  borderTop: `1px solid ${theme.colors.borderOnDark}`,
  margin: `${theme.spacing.xs}px 0`,
} as const

export const navItem = {
  display: 'flex',
  alignItems: 'center',
  gap: `${theme.spacing.sm}px`,
  padding: `${theme.spacing.md}px`,
  color: theme.colors.textOnDark,
  cursor: 'pointer',
} as const

export const navItemActive = {
  ...navItem,
  background: theme.colors.surfaceOnDarkActive,
  borderRight: `3px solid ${theme.colors.navActiveIndicator}`,
} as const

/** A row that is a native button: no button chrome, drawer typography. */
export const actionRow = {
  ...navItem,
  width: '100%',
  background: 'none',
  border: 'none',
  font: 'inherit',
  textAlign: 'left',
} as const

export const footer = {
  ...actionRow,
  marginTop: 'auto',
  borderTop: `1px solid ${theme.colors.borderOnDark}`,
} as const
