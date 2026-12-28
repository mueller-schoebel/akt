/**
 * Spacing and border-radius token definitions — "Papier & Türchen".
 *
 * Spacing keeps the 4px scale this app has always used. Border radii were
 * pulled way down: paper is die-cut, not injection-moulded, and a uniform
 * 12–16px radius stamped on every surface is exactly the "generic app"
 * signature this redesign removes.
 */

/** Spacing scale tokens shared across every screen. */
export interface SpacingTokens {
  xs: number
  sm: number
  md: number
  lg: number
  xl: number
  xxl: number
}

export const spacing: SpacingTokens = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
}

/** Border-radius scale tokens shared across every screen. */
export interface BorderRadiusTokens {
  sm: number
  md: number
  lg: number
  xl: number
}

export const borderRadius: BorderRadiusTokens = {
  sm: 2,
  md: 3,
  lg: 4,
  xl: 6,
}
