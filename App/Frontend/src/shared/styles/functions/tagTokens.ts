/**
 * Ant Design Tag colour tokens (AT-331).
 *
 * Ant Design derives preset tag text as `<color>7` on `<color>1` and status tag
 * text as `colorX` on `colorXBg`; for gold/green/success/error those pairs only
 * reach 2.3-3.6:1. These overrides pin every preset/status colour to the
 * palette's AA-checked `tag*` tokens, so all `<Tag color=...>` call sites stay
 * unchanged and follow the light/dark palette.
 */
import type { ColorTokens, TagVariant } from '../tokens/colors'

/** Ant Design preset tag colours mapped to the palette's tag variant. */
export const TAG_PRESET_VARIANTS: Record<string, TagVariant> = {
  green: 'Success',
  lime: 'Success',
  gold: 'Gold',
  yellow: 'Gold',
  orange: 'Orange',
  volcano: 'Orange',
  red: 'Error',
  magenta: 'Error',
  blue: 'Info',
  geekblue: 'Info',
  purple: 'Purple',
  cyan: 'Cyan',
}

/** Ant Design status tag colours (`success`, `processing` = Info, …) mapped to tag variants. */
export const TAG_STATUS_VARIANTS: Record<string, TagVariant> = {
  Success: 'Success',
  Warning: 'Gold',
  Error: 'Error',
  Info: 'Info',
}

/**
 * Build the `components.Tag` token overrides for one palette.
 * @param c - Raw palette of the resolved theme.
 * @returns Ant Design `components.Tag` token overrides.
 */
export const tagTokens = (c: ColorTokens): Record<string, string> => {
  const out: Record<string, string> = {}
  for (const [preset, v] of Object.entries(TAG_PRESET_VARIANTS)) {
    out[`${preset}1`] = c[`tag${v}Bg`]
    out[`${preset}3`] = c[`tag${v}Border`]
    out[`${preset}7`] = c[`tag${v}Text`]
  }
  for (const [status, v] of Object.entries(TAG_STATUS_VARIANTS)) {
    out[`color${status}`] = c[`tag${v}Text`]
    out[`color${status}Bg`] = c[`tag${v}Bg`]
    out[`color${status}Border`] = c[`tag${v}Border`]
  }
  return out
}
