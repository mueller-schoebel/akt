/**
 * EnvironmentBanner Styles
 *
 * Thin, high-contrast strip above the app header (dark text on the warning colour).
 */

import { theme } from '@shared/styles'

/** The strip itself: slim, centred, impossible to overlook. */
export const banner = {
  background: theme.colors.warning,
  color: theme.colors.textPrimary,
  padding: `${theme.spacing.xs}px ${theme.spacing.md}px`,
  textAlign: 'center',
  fontSize: theme.typography.fontSizeSmall,
  fontWeight: 600,
  lineHeight: 1.4,
} as const

/** Link to the production system. */
export const link = {
  color: theme.colors.textPrimary,
  textDecoration: 'underline',
  // Keeps the address in one piece (it moves to the next line as a whole on narrow screens);
  // only an unusually long URL may break.
  display: 'inline-block',
  overflowWrap: 'anywhere',
} as const
