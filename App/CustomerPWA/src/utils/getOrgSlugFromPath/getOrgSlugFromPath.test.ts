import { describe, it, expect } from 'vitest'
import { getOrgSlugFromPath } from './getOrgSlugFromPath'

describe('getOrgSlugFromPath', () => {
  it('extracts the slug from a bare org path', () => {
    expect(getOrgSlugFromPath('/kunde/test-org')).toBe('test-org')
  })

  it('extracts the slug when followed by additional path segments', () => {
    expect(getOrgSlugFromPath('/kunde/test-org/meine-preise')).toBe('test-org')
  })

  it('returns null for a path without an org slug', () => {
    expect(getOrgSlugFromPath('/')).toBeNull()
  })
})
