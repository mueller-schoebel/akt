/**
 * Typography Token Definitions
 *
 * Font sizes, weights, and family — Mint-Warm CI kit (AT-129): Space Grotesk
 * for headings, Inter for body text.
 */

/**
 *
 */
export interface TypographyTokens {
  fontSize: number
  fontSizeHeading1: number
  fontSizeHeading2: number
  fontSizeHeading3: number
  fontSizeSmall: number
  fontWeight: number
  fontWeightMedium: number
  fontWeightStrong: number
  fontFamily: string
  /** Headings only — applied via global CSS to h1-h6/.ant-typography-title, not an AntD token. */
  fontFamilyHeading: string
}

/**
 * Typography token values
 */
export const typography: TypographyTokens = {
  fontSize: 16,
  fontSizeHeading1: 32,
  fontSizeHeading2: 24,
  fontSizeHeading3: 20,
  fontSizeSmall: 12,
  fontWeight: 400,
  fontWeightMedium: 500,
  fontWeightStrong: 600,
  fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
  fontFamilyHeading:
    '"Space Grotesk", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
}
