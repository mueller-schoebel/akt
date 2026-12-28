/**
 * App Component Styles
 *
 * Colocated styles for the main App.tsx component.
 * Extracted inline styles into organized, reusable style objects.
 */

import { theme } from '@shared/styles'

/**
 * Loading screen container - centered, full height, with gradient background
 */
export const loadingContainer = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  minHeight: '100vh',
  background: theme.gradients.background,
} as const

/**
 * Header bar - sticky top navigation with gradient background.
 * Wraps onto multiple lines instead of forcing its content to overflow on
 * narrow viewports.
 */
export const header = {
  background: theme.gradients.header,
  padding: `${theme.spacing.sm}px ${theme.spacing.lg}px`,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  flexWrap: 'wrap' as const,
  rowGap: `${theme.spacing.sm}px`,
  boxShadow: theme.shadows.sm,
  // Decorative CI accent line — a large non-text area, the only place accent is used.
  borderBottom: `3px solid ${theme.colors.accent}`,
  position: 'sticky' as const,
  top: 0,
  zIndex: 1000,
  height: 'auto',
  minHeight: '64px',
} as const

/** Header bar on mobile - single row, tighter padding */
export const headerMobile = {
  ...header,
  flexWrap: 'nowrap' as const,
  padding: `${theme.spacing.sm}px ${theme.spacing.md}px`,
  gap: `${theme.spacing.sm}px`,
} as const

/**
 * User info container - stacks name and role vertically with tight line height
 */
export const userInfoContainer = {
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'center',
  lineHeight: 1.2,
} as const

/**
 * User info text in header - white color with medium weight
 */
export const headerUserName = {
  color: theme.colors.textOnDark,
  fontWeight: 600,
  fontSize: '14px',
} as const

/**
 * Admin badge - golden/amber color for admin indicator
 */
export const adminBadge = {
  color: theme.colors.roleAdmin,
  fontSize: '11px',
  fontWeight: 700,
  textTransform: 'uppercase',
  letterSpacing: '0.5px',
} as const

/**
 * User badge - soft green color for regular user indicator
 */
export const userBadge = {
  color: theme.colors.roleUser,
  fontSize: '11px',
  fontWeight: 700,
  textTransform: 'uppercase',
  letterSpacing: '0.5px',
} as const

/**
 * Menu button in header - white icon, larger font
 */
export const headerMenuButton = {
  color: theme.colors.textOnDark,
  fontSize: '20px',
} as const

/**
 * Main layout container - full height
 */
export const mainLayout = {
  minHeight: '100vh',
} as const

/**
 * Content wrapper - centered container with card styling
 * Note: colorBgContainer and borderRadiusLG come from Ant Design theme context
 * @param colorBgContainer - Background color from Ant Design theme
 * @param borderRadiusLG - Border radius from Ant Design theme
 * @param isMobile - Whether to use the tighter mobile padding
 * @returns Style object for centered card container
 */
export const contentWrapper = (
  colorBgContainer: string,
  borderRadiusLG: number,
  isMobile = false
) => ({
  width: '100%',
  background: colorBgContainer,
  borderRadius: borderRadiusLG,
  padding: isMobile ? `${theme.spacing.sm}px` : `${theme.spacing.lg}px`,
  minHeight: 'calc(100vh - 112px)',
})

/**
 * Home tab content - welcome section
 */
export const homeTabContent = {
  marginTop: `${theme.spacing.lg}px`,
} as const

/**
 * Home tab description text
 */
export const homeTabDescription = {
  fontSize: `${theme.typography.fontSize}px`,
  display: 'block',
  marginBottom: `${theme.spacing.md}px`,
} as const

/**
 * Features list styling
 */
export const featuresList = {
  fontSize: `${theme.typography.fontSize}px`,
  lineHeight: '1.8',
  color: theme.colors.textBody,
  margin: 0,
  paddingLeft: `${theme.spacing.lg}px`,
  listStylePosition: 'outside',
} as const

/**
 * Loading text styling
 */
export const loadingText = {
  fontSize: `${theme.typography.fontSize}px`,
} as const
