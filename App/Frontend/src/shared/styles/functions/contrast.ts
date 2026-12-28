/**
 * WCAG 2.x contrast helpers (AT-291) — used by the token contrast test so
 * palette changes cannot silently break AA legibility.
 */

/** Minimum contrast for normal text (WCAG AA). */
export const WCAG_AA_TEXT = 4.5
/** Minimum contrast for large text and UI components (WCAG AA). */
export const WCAG_AA_LARGE = 3

/**
 * Relative luminance of a `#rrggbb` colour.
 * @param hex - Colour as `#rrggbb`.
 * @returns Relative luminance in [0, 1].
 */
export function relativeLuminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/**
 * WCAG contrast ratio between two `#rrggbb` colours.
 * @param foreground - Foreground colour.
 * @param background - Background colour.
 * @returns Ratio between 1 and 21.
 */
export function contrastRatio(foreground: string, background: string): number {
  const a = relativeLuminance(foreground)
  const b = relativeLuminance(background)
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
}
