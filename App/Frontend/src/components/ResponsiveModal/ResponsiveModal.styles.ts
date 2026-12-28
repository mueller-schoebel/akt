/**
 * ResponsiveModal Component Styles
 *
 * Colocated styles for the mobile (<768px) full-screen Drawer path.
 * The ≥768px path renders a plain AntD Modal with no custom styling.
 */

import { theme } from '@shared/styles'

/** Header row: back arrow + title, sticky at the top of the drawer. */
export const header = {
  display: 'flex',
  alignItems: 'center',
  gap: `${theme.spacing.sm}px`,
  padding: `${theme.spacing.sm}px ${theme.spacing.md}px`,
  borderBottom: `1px solid ${theme.colors.borderSubtle}`,
} as const

/** Title text next to the back arrow. */
export const title = {
  fontSize: `${theme.typography.fontSizeHeading3}px`,
  fontWeight: theme.typography.fontWeightStrong,
} as const

/** Scrollable body wrapping the modal's children. */
export const content = {
  padding: `${theme.spacing.md}px`,
  overflowY: 'auto' as const,
  flex: 1,
} as const

/** Sticky footer action bar, only rendered when `footer` is provided. */
export const footer = {
  padding: `${theme.spacing.sm}px ${theme.spacing.md}px`,
  borderTop: `1px solid ${theme.colors.borderSubtle}`,
} as const

/** Drawer body override — full-height flex column so content scrolls and footer stays pinned. */
export const drawerBody = {
  display: 'flex',
  flexDirection: 'column' as const,
  padding: 0,
  height: '100%',
} as const
