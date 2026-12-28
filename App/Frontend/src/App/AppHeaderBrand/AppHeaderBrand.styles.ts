import { theme } from '@shared/styles'

/**
 * Header logo mark - monogram next to the app title.
 * `display: block` avoids the inline-image baseline gap, which otherwise pushes the mark above
 * the vertical centre of the brand row.
 */
export const headerLogo = {
  display: 'block',
  height: '30px',
  width: 'auto',
} as const

/** Header logo on mobile - smaller so brand and menu button share one row */
export const headerLogoMobile = {
  display: 'block',
  height: '28px',
  width: 'auto',
} as const

/**
 * Header brand block - logo and title row. A flex box rather than a block: an inline-flex row in
 * a block container sits on a line box, which shifts it above the header's vertical centre.
 */
export const headerBrandColumn = {
  display: 'flex',
  alignItems: 'center',
  lineHeight: 1.2,
} as const

/** Wraps the title so the company line can be anchored directly beneath the title text */
export const headerTitleBlock = {
  position: 'relative',
} as const

/**
 * Header company line - muted white, placed directly under the title text.
 * Absolutely positioned so it takes no space in the brand row: the logo and title stay centred
 * in the header whether or not the line is shown.
 */
export const headerCompany = {
  position: 'absolute',
  top: '100%',
  left: 0,
  whiteSpace: 'nowrap',
  color: theme.colors.textOnDarkMuted,
  fontSize: '12px',
} as const

/**
 * Header title - main branding text in white
 */
export const headerTitle = {
  color: theme.colors.textOnDark,
  margin: 0,
  lineHeight: 1,
  fontSize: `${theme.typography.fontSizeHeading2}px`,
  fontWeight: theme.typography.fontWeightStrong,
} as const
