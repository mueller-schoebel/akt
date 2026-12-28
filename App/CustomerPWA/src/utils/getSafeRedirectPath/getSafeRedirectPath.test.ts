import { describe, it, expect } from 'vitest'
import { getSafeRedirectPath } from './getSafeRedirectPath'

describe('getSafeRedirectPath', () => {
  it('accepts a same-origin relative path', () => {
    expect(getSafeRedirectPath('/kunde/test-org/claim/abc', '/fallback')).toBe(
      '/kunde/test-org/claim/abc'
    )
  })

  it('falls back when the param is missing', () => {
    expect(getSafeRedirectPath(null, '/fallback')).toBe('/fallback')
  })

  it('falls back on a protocol-relative URL', () => {
    expect(getSafeRedirectPath('//evil.com', '/fallback')).toBe('/fallback')
  })

  it('falls back on an absolute URL', () => {
    expect(getSafeRedirectPath('https://evil.com', '/fallback')).toBe('/fallback')
  })

  it('falls back on a backslash-prefixed URL', () => {
    expect(getSafeRedirectPath('/\\evil.com', '/fallback')).toBe('/fallback')
  })

  it('falls back on a path with no leading slash', () => {
    expect(getSafeRedirectPath('evil.com', '/fallback')).toBe('/fallback')
  })
})
