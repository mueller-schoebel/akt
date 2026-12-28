import { describe, it, expect } from 'vitest'
import { isValidWinningNumber } from './isValidWinningNumber'

describe('isValidWinningNumber', () => {
  it('accepts a positive integer', () => {
    expect(isValidWinningNumber(42)).toBe(true)
  })

  it('rejects zero', () => {
    expect(isValidWinningNumber(0)).toBe(false)
  })

  it('rejects a negative number', () => {
    expect(isValidWinningNumber(-5)).toBe(false)
  })

  it('rejects a non-integer', () => {
    expect(isValidWinningNumber(1.5)).toBe(false)
  })

  it('rejects NaN', () => {
    expect(isValidWinningNumber(NaN)).toBe(false)
  })
})
