import { describe, expect, it } from 'vitest'
import { theme as antTheme } from 'antd'
import { createAntDesignTheme } from './theme'
import { palettes } from './tokens'
import { contrastRatio, WCAG_AA_TEXT } from './functions/contrast'

/** Every preset/status colour used as `<Tag color=...>` in the app (AT-331). */
const USED_PRESETS = ['green', 'gold', 'orange', 'red', 'blue', 'purple', 'cyan'] as const
const USED_STATUS = ['Success', 'Error', 'Info', 'Warning'] as const

describe.each(['light', 'dark'] as const)('Tag component tokens in %s mode (AT-331)', (mode) => {
  const tag = createAntDesignTheme(mode).components.Tag as Record<string, string>
  const surface = palettes[mode].surface

  it.each(USED_PRESETS)('preset %s: text >= 4.5:1 on its background', (preset) => {
    expect(contrastRatio(tag[`${preset}7`], tag[`${preset}1`])).toBeGreaterThanOrEqual(WCAG_AA_TEXT)
    expect(contrastRatio(tag[`${preset}7`], surface)).toBeGreaterThanOrEqual(WCAG_AA_TEXT)
  })

  it.each(USED_STATUS)('status %s: text >= 4.5:1 on its background', (status) => {
    expect(contrastRatio(tag[`color${status}`], tag[`color${status}Bg`])).toBeGreaterThanOrEqual(
      WCAG_AA_TEXT
    )
  })
})

describe.each(['light', 'dark'] as const)('Error colour in %s mode', (mode) => {
  const token = antTheme.getDesignToken(createAntDesignTheme(mode))
  // Ant Design writes white as `#fff`; the contrast helper needs six digits.
  const hex = (value: string) => value.replace(/^#(.)(.)(.)$/, '#$1$1$2$2$3$3')

  it.each(['colorBgLayout', 'colorBgContainer', 'colorBgElevated'] as const)(
    'error text >= 4.5:1 on %s',
    (surface) => {
      expect(contrastRatio(hex(token.colorError), hex(token[surface]))).toBeGreaterThanOrEqual(
        WCAG_AA_TEXT
      )
    }
  )

  it('text on a filled danger button >= 4.5:1', () => {
    expect(
      contrastRatio(hex(token.colorTextLightSolid), hex(token.colorError))
    ).toBeGreaterThanOrEqual(WCAG_AA_TEXT)
  })
})
