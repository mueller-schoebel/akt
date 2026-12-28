/**
 * Colour tokens as CSS custom properties (AT-292).
 *
 * `theme.colors.*` resolves to `var(--color-*)`, so every existing consumer
 * (inline styles, style objects, styled files, SVG fills) follows the active
 * theme with no hook or re-render. The concrete hex values come from the two
 * palettes and are emitted once as CSS by `buildColorVarsCss()` — no literals here.
 * Anything that needs a real colour value (Ant Design seed tokens, contrast
 * maths) uses the raw palettes via `palettes` instead.
 */
import { colors, type ColorTokens } from './colors'
import { darkColors } from './colors.dark'

/** The two selectable resolved themes. */
export type ResolvedTheme = 'light' | 'dark'

/** Raw palettes by resolved theme. */
export const palettes: Record<ResolvedTheme, ColorTokens> = { light: colors, dark: darkColors }

/**
 * CSS custom property name for a colour token.
 * @param key - Token key, e.g. `textOnDark`.
 * @returns The property name, e.g. `--color-text-on-dark`.
 */
export const colorVarName = (key: keyof ColorTokens): string =>
  `--color-${key.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`

/** Colour tokens whose values are `var(--color-*)` references (theme-reactive in CSS). */
export const cssColors = Object.fromEntries(
  (Object.keys(colors) as (keyof ColorTokens)[]).map((key) => [key, `var(${colorVarName(key)})`])
) as unknown as ColorTokens

/**
 * Custom-property declarations for one palette.
 * @param palette - Palette to serialise.
 * @returns Space-separated `--color-*: value;` declarations.
 */
const declarations = (palette: ColorTokens): string =>
  (Object.keys(palette) as (keyof ColorTokens)[])
    .map((key) => `${colorVarName(key)}: ${palette[key]};`)
    .join(' ')

/**
 * CSS defining every colour variable for light (default) and dark
 * (`:root[data-theme='dark']`), plus the matching native `color-scheme`.
 * @returns A CSS string for injection into the document.
 */
export function buildColorVarsCss(): string {
  return (
    `:root { ${declarations(colors)} color-scheme: light; }\n` +
    `:root[data-theme='dark'] { ${declarations(darkColors)} color-scheme: dark; }`
  )
}
