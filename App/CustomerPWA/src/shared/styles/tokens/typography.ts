/**
 * Typography Token Definitions — "Papier & Türchen".
 *
 * Two self-hosted families (see the `@font-face` blocks in `src/index.css`),
 * replacing the system font stack this app used to share with `App/Frontend`:
 *
 * - **Fraunces** (`fontFamilyDisplay`) — titles and, above all, door
 *   numbers. Its `opsz` axis is why it earns its bytes here: the same face
 *   is set at 15px in the app header and 64px in the today hero.
 *   The decorative `SOFT`/`WONK` axes are deliberately not shipped — they
 *   cost 53 KB and act almost entirely on lowercase letterforms, which is
 *   not what this app sets in Fraunces.
 * - **Barlow** (`fontFamily`) — everything read and every control.
 *   Slightly condensed grotesque; holds long German compounds and long
 *   winning numbers without shrinking.
 *
 * Both ship `latin` + `latin-ext` subsets, so a sponsor name with Eastern
 * European characters doesn't fall back mid-word.
 */

/** Font, size, and weight tokens shared across every screen. */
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
  fontFamilyDisplay: string
}

export const typography: TypographyTokens = {
  fontSize: 16,
  fontSizeHeading1: 30,
  fontSizeHeading2: 22,
  fontSizeHeading3: 18,
  fontSizeSmall: 13,
  fontWeight: 400,
  fontWeightMedium: 500,
  fontWeightStrong: 600,
  fontFamily: "'Barlow', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
  fontFamilyDisplay: "'Fraunces', 'Iowan Old Style', Georgia, 'Times New Roman', serif",
}
