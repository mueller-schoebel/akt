import { describe, it, expect } from 'vitest'
import { renderHook } from '@testing-library/react'
import { useCurrencyPriceFormat } from './useCurrencyPriceFormat'

describe('useCurrencyPriceFormat', () => {
  it('exposes EUR conventions: comma decimals, symbol after the amount', () => {
    const { result } = renderHook(() => useCurrencyPriceFormat('EUR'))
    expect(result.current.symbol).toBe('€')
    expect(result.current.symbolPosition).toBe('suffix')
    expect(result.current.decimalSeparator).toBe(',')
    expect(result.current.formatPrice(1234.5)).toBe('1.234,50')
  })

  it('exposes USD conventions: dot decimals, symbol before the amount', () => {
    const { result } = renderHook(() => useCurrencyPriceFormat('USD'))
    expect(result.current.symbol).toBe('$')
    expect(result.current.symbolPosition).toBe('prefix')
    expect(result.current.decimalSeparator).toBe('.')
    expect(result.current.formatPrice(1234.5)).toBe('1,234.50')
  })

  it.each([
    ['9,00', 9],
    ['9.00', 9],
    ['9,00 €', 9],
    ['1.234,50', 1234.5],
    ['1.234', 1234],
    ['1.234.567,89', 1234567.89],
    ['', 0],
  ])('parses EUR input %j as %d', (input, expected) => {
    const { result } = renderHook(() => useCurrencyPriceFormat('EUR'))
    expect(result.current.parsePrice(input)).toBe(expected)
  })

  it.each([
    ['9.00', 9],
    ['9,00', 9],
    ['$ 9.00', 9],
    ['1,234.50', 1234.5],
    ['1,234', 1234],
    ['1,234,567.89', 1234567.89],
  ])('parses USD input %j as %d', (input, expected) => {
    const { result } = renderHook(() => useCurrencyPriceFormat('USD'))
    expect(result.current.parsePrice(input)).toBe(expected)
  })

  it('parses undefined input as 0', () => {
    const { result } = renderHook(() => useCurrencyPriceFormat('EUR'))
    expect(result.current.parsePrice(undefined)).toBe(0)
  })
})
