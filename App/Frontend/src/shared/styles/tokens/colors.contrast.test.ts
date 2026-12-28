import { describe, expect, it } from 'vitest'
import { colors } from './colors'
import { contrastRatio, WCAG_AA_LARGE, WCAG_AA_TEXT } from '../functions/contrast'

type Pair = [fg: keyof typeof colors, bg: keyof typeof colors]

/** Text tokens that appear on the light page/card/panel surfaces. */
const textOnLight: Pair[] = [
  ['textPrimary', 'background'],
  ['textPrimary', 'surface'],
  ['textPrimary', 'surfaceVariant'],
  ['textSecondary', 'background'],
  ['textSecondary', 'surface'],
  ['textSecondary', 'surfaceVariant'],
  ['textMuted', 'background'],
  ['textMuted', 'surface'],
  ['textPlaceholder', 'surface'], // AT-293: Select/Input placeholders
  ['textBody', 'surface'],
  ['textEmphasis', 'surfaceHint'],
  ['textSubtle', 'surface'],
  ['textSubtle', 'surfaceHint'],
  ['accentInk', 'background'],
  ['accentInk', 'surface'],
  ['accentInk', 'surfaceVariant'],
  ['primary', 'background'],
  ['primary', 'surface'],
  ['statusInfo', 'surface'],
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

/** Content on the dark primary header/drawer and on the accent area. */
const onDark: Pair[] = [
  ['textOnDark', 'primary'],
  ['textOnDark', 'primaryLight'],
  ['primary', 'accent'],
]

describe('WCAG AA contrast of declared colour pairs (AT-291)', () => {
  it.each(textOnLight)('%s on %s >= 4.5:1', (fg, bg) => {
    expect(contrastRatio(colors[fg], colors[bg])).toBeGreaterThanOrEqual(WCAG_AA_TEXT)
  })

  it.each(onDark)('%s on %s >= 4.5:1', (fg, bg) => {
    expect(contrastRatio(colors[fg], colors[bg])).toBeGreaterThanOrEqual(WCAG_AA_TEXT)
  })

  it('scrollbar thumb is visible (>= 3:1) against its track', () => {
    expect(contrastRatio(colors.scrollbarThumb, colors.scrollbarTrack)).toBeGreaterThanOrEqual(
      WCAG_AA_LARGE
    )
  })

  it('documents why accent / accentDark must not be used as text on light surfaces', () => {
    expect(contrastRatio(colors.accent, colors.surface)).toBeLessThan(WCAG_AA_LARGE)
    expect(contrastRatio(colors.accentDark, colors.surface)).toBeLessThan(WCAG_AA_TEXT)
  })
})
