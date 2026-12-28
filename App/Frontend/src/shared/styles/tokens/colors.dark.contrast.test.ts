import { describe, expect, it } from 'vitest'
import { colors } from './colors'
import { darkColors } from './colors.dark'
import { buildColorVarsCss, colorVarName, cssColors } from './colorVars'
import { contrastRatio, WCAG_AA_LARGE, WCAG_AA_TEXT } from '../functions/contrast'

type Key = keyof typeof darkColors
type Pair = [fg: Key, bg: Key]

/** Text/foreground tokens on the dark page, card, panel and hint surfaces (AT-292). */
const textOnDarkSurfaces: Pair[] = [
  ['textPrimary', 'background'],
  ['textPrimary', 'surface'],
  ['textPrimary', 'surfaceVariant'],
  ['textPrimary', 'surfaceMuted'],
  ['textSecondary', 'background'],
  ['textSecondary', 'surface'],
  ['textSecondary', 'surfaceVariant'],
  ['textMuted', 'background'],
  ['textMuted', 'surface'],
  ['textBody', 'surface'],
  ['textPlaceholder', 'surface'], // AT-293: Select/Input placeholders
  ['textMuted', 'surfaceVariant'], // AT-293: Typography secondary in popups
  ['textEmphasis', 'surfaceHint'],
  ['textSubtle', 'surface'],
  ['textSubtle', 'surfaceHint'],
  ['accentInk', 'background'],
  ['accentInk', 'surface'],
  ['accentInk', 'surfaceVariant'],
  ['chartPrimary', 'surface'],
  ['statusInfo', 'surface'],
  ['statusInfo', 'surfaceInfo'],
  ['statusSuccess', 'surface'],
  ['statusSuccessStrong', 'surface'],
  ['statusError', 'surface'],
  ['tagSuccessText', 'tagSuccessBg'], // AT-331: Tag text on its tint
  ['tagSuccessText', 'surface'],
  ['tagGoldText', 'tagGoldBg'], // AT-331: Tag text on its tint
  ['tagGoldText', 'surface'],
  ['tagOrangeText', 'tagOrangeBg'], // AT-331: Tag text on its tint
  ['tagOrangeText', 'surface'],
  ['tagErrorText', 'tagErrorBg'], // AT-331: Tag text on its tint
  ['tagErrorText', 'surface'],
  ['tagInfoText', 'tagInfoBg'], // AT-331: Tag text on its tint
  ['tagInfoText', 'surface'],
  ['tagPurpleText', 'tagPurpleBg'], // AT-331: Tag text on its tint
  ['tagPurpleText', 'surface'],
  ['tagCyanText', 'tagCyanBg'], // AT-331: Tag text on its tint
  ['tagCyanText', 'surface'],
]

/** Content on the (still navy) header/drawer and the accent-coloured buttons. */
const onBrand: Pair[] = [
  ['textOnDark', 'primary'],
  ['textOnDark', 'primaryLight'],
  ['background', 'accent'], // dark text on mint buttons (colorTextLightSolid)
]

describe('dark palette WCAG AA contrast (AT-292)', () => {
  it.each(textOnDarkSurfaces)('%s on %s >= 4.5:1', (fg, bg) => {
    expect(contrastRatio(darkColors[fg], darkColors[bg])).toBeGreaterThanOrEqual(WCAG_AA_TEXT)
  })

  it.each(onBrand)('%s on %s >= 4.5:1', (fg, bg) => {
    expect(contrastRatio(darkColors[fg], darkColors[bg])).toBeGreaterThanOrEqual(WCAG_AA_TEXT)
  })

  it('scrollbar thumb is visible (>= 3:1) against its track', () => {
    expect(
      contrastRatio(darkColors.scrollbarThumb, darkColors.scrollbarTrack)
    ).toBeGreaterThanOrEqual(WCAG_AA_LARGE)
  })
})

describe('light/dark palette plumbing (AT-292)', () => {
  it('both palettes define exactly the same tokens', () => {
    expect(Object.keys(darkColors).sort()).toEqual(Object.keys(colors).sort())
  })

  it('theme colours are CSS variable references, one per token', () => {
    expect(cssColors.textPrimary).toBe('var(--color-text-primary)')
    expect(colorVarName('textOnDarkMuted')).toBe('--color-text-on-dark-muted')
  })

  it('emits light defaults and a dark override for every token', () => {
    const css = buildColorVarsCss()
    const [light, dark] = css.split("\n:root[data-theme='dark']")
    for (const key of Object.keys(colors) as Key[]) {
      expect(light).toContain(`${colorVarName(key)}: ${colors[key]};`)
      expect(dark).toContain(`${colorVarName(key)}: ${darkColors[key]};`)
    }
    expect(light).toContain('color-scheme: light')
    expect(dark).toContain('color-scheme: dark')
  })
})
