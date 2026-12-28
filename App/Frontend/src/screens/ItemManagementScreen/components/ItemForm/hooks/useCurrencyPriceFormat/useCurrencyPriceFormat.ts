import { formatNumber, getCurrencyFormat } from '@shared/utils'
import type { CurrencyFormat } from '@shared/utils'

/**
 * Reads a price typed in the currency's own convention. Accepts both '.' and ',' as decimal
 * separator: a lone separator followed by exactly three digits is a thousands group when it is
 * the currency's group separator, otherwise it is a decimal separator.
 * @param value - Raw input text (may contain the currency symbol and spaces)
 * @param format - Number-format conventions of the currency
 * @returns Parsed numeric value, or 0 if the input has no number
 */
const readPrice = (value: string | undefined, format: CurrencyFormat): number => {
  if (!value) return 0
  const cleaned = value.replace(/[^\d.,-]/g, '')
  const separators = cleaned.replace(/[^.,]/g, '')
  const hasDot = separators.includes('.')
  const hasComma = separators.includes(',')

  let normalized = cleaned
  if (hasDot && hasComma) {
    const decimal = cleaned.lastIndexOf('.') > cleaned.lastIndexOf(',') ? '.' : ','
    const grouping = decimal === '.' ? ',' : '.'
    normalized = cleaned.split(grouping).join('').replace(decimal, '.')
  } else if (separators.length > 1) {
    normalized = cleaned.replace(/[.,]/g, '')
  } else if (separators.length === 1) {
    const separator = separators
    const digitsAfter = cleaned.length - cleaned.indexOf(separator) - 1
    const isGrouping = separator === format.groupSeparator && digitsAfter === 3
    normalized = isGrouping ? cleaned.replace(separator, '') : cleaned.replace(separator, '.')
  }
  return parseFloat(normalized) || 0
}

/**
 * Number-format conventions and parser/formatter for the unit price input, derived from the
 * organization's currency (same conventions as the price lists), independent of the UI language.
 * @param currency - ISO 4217 currency code of the organization (e.g., 'EUR', 'USD')
 * @returns Symbol and its position, decimal separator, and `parsePrice` / `formatPrice`.
 */
export function useCurrencyPriceFormat(currency: string) {
  const format = getCurrencyFormat(currency)

  /**
   * Parses the price text typed in the input.
   * @param value - Price string as shown in the input
   * @returns Parsed numeric value
   */
  const parsePrice = (value: string | undefined) => readPrice(value, format)

  /**
   * Formats the price for display with the currency's separators and two decimals.
   * @param value - Number or string to format
   * @returns Formatted price string without the currency symbol
   */
  const formatPrice = (value: number | string | null | undefined) =>
    formatNumber(value, format.locale)

  return {
    symbol: format.symbol,
    symbolPosition: format.symbolPosition,
    decimalSeparator: format.decimalSeparator,
    parsePrice,
    formatPrice,
  }
}
