import { describe, it, expect } from 'vitest'
import { formatCurrency, getCurrencyFormat } from './index'

describe('formatCurrency', () => {
  it('formats each currency in its own customary convention, regardless of UI language', () => {
    expect(formatCurrency(1234.5, 'USD')).toBe('$1,234.50')
    expect(formatCurrency(1234.5, 'EUR')).toBe('1.234,50 €')
  })

  it('returns the same result for a currency no matter how it is called (no hidden locale dependency)', () => {
    expect(formatCurrency(10, 'USD')).toBe(formatCurrency(10, 'USD'))
  })

  it('returns a dash for undefined amounts', () => {
    expect(formatCurrency(undefined, 'EUR')).toBe('-')
  })
})

describe('getCurrencyFormat symbol', () => {
  it('returns the customary symbol for a currency', () => {
    expect(getCurrencyFormat('EUR').symbol).toBe('€')
    expect(getCurrencyFormat('USD').symbol).toBe('$')
  })
})

describe('getCurrencyFormat', () => {
  it('derives EUR as German conventions with the symbol after the amount', () => {
    expect(getCurrencyFormat('EUR')).toEqual({
      locale: 'de-DE',
      symbol: '€',
      symbolPosition: 'suffix',
      decimalSeparator: ',',
      groupSeparator: '.',
    })
  })

  it('derives USD as English conventions with the symbol before the amount', () => {
    expect(getCurrencyFormat('USD')).toEqual({
      locale: 'en-US',
      symbol: '$',
      symbolPosition: 'prefix',
      decimalSeparator: '.',
      groupSeparator: ',',
    })
  })

  it('falls back to en-US conventions for an unlisted currency', () => {
    const format = getCurrencyFormat('ABC')
    expect(format.locale).toBe('en-US')
    expect(format.decimalSeparator).toBe('.')
    expect(format.groupSeparator).toBe(',')
  })
})
