import { describe, it, expect } from 'vitest'
import { replaceOrgSlugInPath } from './replaceOrgSlugInPath'

describe('replaceOrgSlugInPath', () => {
  it('swaps the slug in a bare org path', () => {
    expect(replaceOrgSlugInPath('/kunde/falken04', 'altstadt-markt')).toBe(
      '/kunde/altstadt-markt'
    )
  })

  it('preserves additional path segments after the slug', () => {
    expect(replaceOrgSlugInPath('/kunde/falken04/konto', 'altstadt-markt')).toBe(
      '/kunde/altstadt-markt/konto'
    )
  })

  it('falls back to the bare org path when the input has no org slug', () => {
    expect(replaceOrgSlugInPath('/', 'altstadt-markt')).toBe('/kunde/altstadt-markt')
  })
})
