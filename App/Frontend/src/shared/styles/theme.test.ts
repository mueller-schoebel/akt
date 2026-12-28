import { describe, expect, it } from 'vitest'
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
