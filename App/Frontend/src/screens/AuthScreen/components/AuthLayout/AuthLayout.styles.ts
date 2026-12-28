/**
 * AuthLayout Component Styles
 *
 * Colocated styles for the AuthLayout component.
 * Two-column layout with branding on left, form on right — collapses to a
 * single column below the md breakpoint.
 */

import { theme } from '@shared/styles'

/**
 * Main container - centered, full height, with gradient background
 * @param isMobile - Whether the viewport is below the md breakpoint
 * @returns Style object for the container element
 */
export const container = (isMobile: boolean) => ({
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  minHeight: '100vh',
  background: theme.gradients.background,
  padding: `${isMobile ? theme.spacing.md : theme.spacing.lg}px`,
})

/**
 * Grid wrapper - two-column layout with card styling, collapses to one
 * column below the md breakpoint
 * @param isMobile - Whether the viewport is below the md breakpoint
 * @returns Style object for the grid wrapper element
 */
export const gridWrapper = (isMobile: boolean) => ({
  display: 'grid',
  gridTemplateColumns: isMobile ? '1fr' : '1fr 1fr',
  width: '100%',
  maxWidth: '1200px',
  background: theme.colors.surface,
  borderRadius: `${theme.borderRadius.xl}px`,
  overflow: 'hidden',
  boxShadow: theme.shadows.panel,
})

/**
 * Left column - branding section with brand gradient background
 * @param isMobile - Whether the viewport is below the md breakpoint
 * @returns Style object for the branding column element
 */
export const brandingColumn = (isMobile: boolean) => ({
  background: theme.gradients.header,
  padding: `${isMobile ? theme.spacing.lg : theme.spacing.xxl}px`,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  color: theme.colors.textOnDark,
  position: 'relative' as const,
})

/** Top-right corner of the branding column, holds the ThemeToggle (AT-293) */
export const themeToggleSlot = {
  position: 'absolute' as const,
  top: theme.spacing.sm,
  right: theme.spacing.sm,
}

/**
 * Right column - form section with generous padding
 * @param isMobile - Whether the viewport is below the md breakpoint
 * @returns Style object for the form column element
 */
export const formColumn = (isMobile: boolean) => ({
  padding: isMobile
    ? `${theme.spacing.lg}px`
    : `${theme.spacing.xxl}px ${Math.floor(theme.spacing.xxl * 1.33)}px`,
})

/**
 * Default branding text container
 */
export const brandingContent = {
  textAlign: 'center' as const,
} as const

/**
 * Branding logo mark - monogram above the title
 */
export const brandingLogo = {
  // The mark's glyphs occupy only ~half of its 240x140 viewBox, so it needs a wide box
  width: '180px',
  height: 'auto',
  marginBottom: `${theme.spacing.md}px`,
} as const

/**
 * Branding main title - smaller below the md breakpoint so it doesn't wrap
 * to single words in the collapsed column
 * @param isMobile - Whether the viewport is below the md breakpoint
 * @returns Style object for the branding title element
 */
export const brandingTitle = (isMobile: boolean) => ({
  color: theme.colors.textOnDark,
  fontSize: isMobile ? '32px' : '48px',
  marginBottom: `${theme.spacing.md}px`,
})

/**
 * Branding subtitle
 */
export const brandingSubtitle = {
  color: theme.colors.textOnDarkStrong,
  fontWeight: 400,
} as const
