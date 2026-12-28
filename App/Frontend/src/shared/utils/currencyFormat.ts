/**
 * Currency formatting: amounts and symbols follow the currency's customary convention,
 * never the UI language.
 */

/**
 * Maps an ISO 4217 currency code to the locale whose grouping/decimal
 * conventions are customary for that currency (e.g. EUR always renders as
 * "1.234,56 €", USD always as "$1,234.56") — deliberately independent of the
 * UI's display language, so the same currency always looks the same
 * regardless of whether the viewer's interface is in German or English.
 * Currencies not listed here fall back to 'en-US' formatting conventions
 * (period decimal, comma grouping), which is the most internationally
 * recognized convention for an otherwise-unlisted currency.
 */
const CURRENCY_LOCALES: Record<string, string> = {
  EUR: 'de-DE',
  USD: 'en-US',
  GBP: 'en-GB',
  CHF: 'de-CH',
  JPY: 'ja-JP',
  CNY: 'zh-CN',
  CAD: 'en-CA',
  AUD: 'en-AU',
  SEK: 'sv-SE',
  NOK: 'nb-NO',
  DKK: 'da-DK',
  PLN: 'pl-PL',
  CZK: 'cs-CZ',
  HUF: 'hu-HU',
}

/**
 * The locale whose number-formatting conventions are customary for a given
 * currency, independent of the UI's display language.
 * @param currency - ISO 4217 currency code (e.g., 'EUR', 'USD')
 * @returns The formatting locale for that currency.
 */
const getCurrencyLocale = (currency: string): string => CURRENCY_LOCALES[currency] ?? 'en-US'

/**
 * Formatiert einen Betrag als Währung, immer im für diese Währung üblichen
 * Format (unabhängig von der UI-Sprache)
 * @param amount - Amount to format
 * @param currency - ISO 4217 currency code (e.g., 'EUR', 'USD') — always the organization's own currency, never guessed from locale
 * @returns Formatted currency string
 */
export const formatCurrency = (amount: number | undefined, currency: string): string => {
  if (amount === undefined || amount === null) return '-'

  return new Intl.NumberFormat(getCurrencyLocale(currency), {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount)
}

/**
 * Number-format conventions for entering or displaying an amount in a currency.
 * All values are derived from `Intl.NumberFormat` for the currency's customary locale.
 */
export interface CurrencyFormat {
  /** Locale whose conventions apply (the same one `formatCurrency` uses). */
  locale: string
  /** Currency symbol as rendered for that locale, e.g. '€' or '$'. */
  symbol: string
  /** Whether the symbol is rendered before ('prefix') or after ('suffix') the amount. */
  symbolPosition: 'prefix' | 'suffix'
  /** Decimal separator of the locale, e.g. ',' or '.'. */
  decimalSeparator: string
  /** Group (thousands) separator of the locale, e.g. '.' or ','. */
  groupSeparator: string
}

/**
 * Derives the number-format conventions for a currency from `Intl.NumberFormat`.
 * Independent of the UI language: the same currency always yields the same format.
 * @param currency - ISO 4217 currency code (e.g., 'EUR', 'USD')
 * @returns Locale, symbol, symbol position and separators for that currency
 */
export const getCurrencyFormat = (currency: string): CurrencyFormat => {
  const locale = getCurrencyLocale(currency)
  const parts = new Intl.NumberFormat(locale, {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).formatToParts(1234.5)

  /**
   * Returns the value of the first number-format part of the given type.
   * @param type - Intl number-format part type to look up.
   * @returns The part's text, or undefined if the locale renders no such part.
   */
  const valueOf = (type: Intl.NumberFormatPartTypes): string | undefined =>
    parts.find((part) => part.type === type)?.value
  const symbolIndex = parts.findIndex((part) => part.type === 'currency')
  const integerIndex = parts.findIndex((part) => part.type === 'integer')

  return {
    locale,
    symbol: valueOf('currency') ?? currency,
    symbolPosition: symbolIndex !== -1 && symbolIndex < integerIndex ? 'prefix' : 'suffix',
    decimalSeparator: valueOf('decimal') ?? '.',
    groupSeparator: valueOf('group') ?? '',
  }
}
