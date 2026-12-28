/**
 * Centralized Design System Tokens
 *
 * Single source of truth for all design values used throughout the application.
 * Tokens are organized into atomic files by semantic category.
 *
 * Usage:
 *   import { theme } from '@/shared/styles/theme'
 *   const color = theme.colors.primary
 *   const spacing = theme.spacing.md
 */

import { theme as antTheme } from 'antd'
import {
  cssColors,
  palettes,
  type ResolvedTheme,
  spacing,
  typography,
  borderRadius,
  sizes,
  shadows,
  gradients,
  zIndex,
  type ColorTokens,
  type SpacingTokens,
  type TypographyTokens,
  type BorderRadiusTokens,
  type SizeTokens,
  type ShadowTokens,
  type GradientTokens,
  type ZIndexTokens,
} from './tokens'
import { tagTokens } from './functions/tagTokens'

/**
 * Design system theme interface with all token categories
 */
export interface Theme {
  colors: ColorTokens
  spacing: SpacingTokens
  typography: TypographyTokens
  borderRadius: BorderRadiusTokens
  sizes: SizeTokens
  shadows: ShadowTokens
  gradients: GradientTokens
  zIndex: ZIndexTokens
}

/**
 * Centralized theme configuration for Ant Design and custom components
 *
 * All values reference atomic token definitions.
 * Changes to token files automatically propagate here.
 * `colors` are `var(--color-*)` references (AT-292) so they follow the active
 * light/dark theme in any CSS context; use `palettes` for raw hex values.
 */
export const theme: Theme = {
  colors: cssColors,
  spacing,
  typography,
  borderRadius,
  sizes,
  shadows,
  gradients,
  zIndex,
}

/**
 * Extract Ant Design compatible theme configuration from design tokens
 * This is what gets passed to Ant Design's ConfigProvider
 * Ant Design computes derived shades from hex seeds, so this reads the raw
 * palette of the resolved theme (not the `var()` references in `theme.colors`).
 * @param mode - Resolved theme; dark adds `darkAlgorithm` and the dark palette.
 * @returns Ant Design theme configuration object
 */
export const createAntDesignTheme = (mode: ResolvedTheme = 'light') => {
  const c = palettes[mode]
  const dark = mode === 'dark'
  return {
    algorithm: dark ? antTheme.darkAlgorithm : antTheme.defaultAlgorithm,
    token: {
      // Brand Colors
      // Dark: the navy header colour is invisible on dark surfaces, so the mint accent
      // becomes the interactive colour (with dark text via colorTextLightSolid).
      colorPrimary: dark ? c.accent : c.primary,
      ...(dark ? { colorTextLightSolid: c.background } : {}),
      colorSuccess: c.success,
      colorWarning: c.warning,
      colorError: c.error,
      colorInfo: c.info,

      // Surfaces, text, borders & links (Mint-Warm light theme, AT-291).
      // accentInk, never accent, for links: accent is only ~1.9:1 on white.
      colorBgLayout: c.background,
      colorBgContainer: c.surface,
      colorBgElevated: dark ? c.surfaceVariant : c.surface,
      colorText: c.textPrimary,
      colorTextSecondary: c.textSecondary,
      // Ant Design's derived description/placeholder/tertiary greys land at
      // 1.8-4.4:1 on the surfaces (Typography `secondary`, Statistic titles, Select
      // placeholders) in both themes, so pin them to AA-checked palette tokens (AT-293).
      colorTextDescription: c.textMuted,
      colorTextTertiary: c.textMuted,
      colorTextPlaceholder: c.textPlaceholder,
      colorBorder: c.borderDefault,
      colorBorderSecondary: c.border,
      colorLink: c.accentInk,
      colorLinkHover: dark ? c.accent : c.primary,
      colorLinkActive: dark ? c.accentDark : c.primaryLight,

      // Typography
      fontSize: theme.typography.fontSize,
      fontSizeHeading1: theme.typography.fontSizeHeading1,
      fontSizeHeading2: theme.typography.fontSizeHeading2,
      fontSizeHeading3: theme.typography.fontSizeHeading3,
      fontWeightStrong: theme.typography.fontWeightStrong,
      fontFamily: theme.typography.fontFamily,

      // Spacing & Sizing
      borderRadius: theme.borderRadius.md,
      borderRadiusLG: theme.borderRadius.ui,

      // Components
      controlHeight: theme.sizes.buttonHeight,
      controlHeightLG: theme.sizes.buttonHeightLg,
    },
    components: {
      Button: {
        primaryShadow: theme.shadows.md,
        controlHeight: theme.sizes.buttonHeight,
        controlHeightLG: theme.sizes.buttonHeightLg,
      },
      Input: {
        controlHeight: theme.sizes.inputHeight,
      },
      Card: {
        borderRadiusLG: theme.borderRadius.ui,
      },
      // Table's empty-state text ("No data", custom emptyText) is styled with
      // colorTextDisabled (~2:1 in both themes) although it is a message, not a
      // disabled control; Table-scoped override keeps real disabled controls greyed (AT-293).
      Table: {
        colorTextDisabled: c.textMuted,
      },
      // Tag text/background are pinned to AA-checked palette pairs (AT-331): Ant Design's
      // derived preset (`<color>7` on `<color>1`) and status (`colorX` on `colorXBg`) pairs
      // land at 2.3-3.6:1 for gold/green/success/error. See `tagTokens`.
      Tag: tagTokens(c),
    },
  }
}
