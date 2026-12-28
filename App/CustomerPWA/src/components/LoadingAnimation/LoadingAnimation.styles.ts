/**
 * LoadingAnimation Component Styles
 *
 * Festive Christmas tree build-up animation for data loading states.
 */

import type { CSSProperties } from 'react'
import { colors, spacing, typography } from '../../shared/styles/tokens'

/** Available size keys. */
export type LoadingSize = 'small' | 'medium' | 'large'

/** Color variant for ground/background. */
export type LoadingVariant = 'default' | 'onPrimary'

/** Pixel dimensions for the tree pictogram. */
export const SIZES: Record<LoadingSize, { width: number; height: number }> = {
  small: { width: 32, height: 40 },
  medium: { width: 56, height: 70 },
  large: { width: 80, height: 100 },
}

export const container: CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'center',
  justifyContent: 'center',
  gap: spacing.sm + 2,
  padding: `${spacing.md}px 0`,
  userSelect: 'none',
}

/**
 * Returns SVG container dimensions based on size.
 * @param size - Pictogram size.
 * @returns CSS properties for the SVG wrapper.
 */
export function getSvgBox(size: LoadingSize): CSSProperties {
  const dim = SIZES[size]
  return {
    width: dim.width,
    height: dim.height,
    overflow: 'visible',
    display: 'block',
    flexShrink: 0,
  }
}

/**
 * Returns label typography based on variant.
 * @param variant - Visual variant.
 * @returns CSS properties for the label.
 */
export function getLabelStyle(variant: LoadingVariant): CSSProperties {
  return {
    fontFamily: typography.fontFamily,
    fontSize: typography.fontSizeSmall,
    fontWeight: typography.fontWeightMedium,
    letterSpacing: '0.02em',
    color: variant === 'onPrimary' ? 'rgba(250, 246, 238, 0.95)' : colors.textSecondary,
    textAlign: 'center',
  }
}

/**
 * Theme colors for the tree layers and star.
 */
export const PALETTES = {
  default: {
    trunk: '#0C302A',
    foliage: colors.primary, // #14453C
    foliageTier2: '#19554A',
    foliageTier3: '#21604F',
    star: colors.win, // #A87A24
    bauble: colors.win,
  },
  onPrimary: {
    trunk: 'rgba(250, 246, 238, 0.45)',
    foliage: '#FFFCF4',
    foliageTier2: '#FAF6EE',
    foliageTier3: '#EFE5D4',
    star: colors.winOnPrimary, // #E8B95C
    bauble: colors.winOnPrimary,
  },
} as const
