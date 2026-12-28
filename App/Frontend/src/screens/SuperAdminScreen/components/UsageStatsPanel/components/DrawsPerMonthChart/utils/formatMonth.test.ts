import { describe, expect, it } from 'vitest'
import { formatMonth } from './formatMonth'

describe('formatMonth', () => {
  it('formats a month key as a long label in the given locale', () => {
    expect(formatMonth('2026-08', 'en', 'long')).toBe('August 2026')
    expect(formatMonth('2026-08', 'de', 'long')).toBe('August 2026')
  })

  it('keeps January and December in their own year (no timezone shift)', () => {
    expect(formatMonth('2026-01', 'en', 'long')).toBe('January 2026')
    expect(formatMonth('2025-12', 'en', 'long')).toBe('December 2025')
  })

  it('uses a two-digit year for the short label', () => {
    expect(formatMonth('2026-03', 'en', 'short')).toBe('Mar 26')
  })
})
