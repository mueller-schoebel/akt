/**
 * Formats a `YYYY-MM` month key for display in the given locale (#1099).
 * @param month - The month key, e.g. `2026-08`.
 * @param locale - A BCP 47 locale, e.g. the active i18n language.
 * @param style - `short` for axis ticks (`Aug. 26`), `long` for the table (`August 2026`).
 * @returns The localized month label.
 */
export function formatMonth(month: string, locale: string, style: 'short' | 'long'): string {
  const [year, monthNumber] = month.split('-').map(Number)
  const date = new Date(Date.UTC(year, monthNumber - 1, 1))
  return new Intl.DateTimeFormat(locale, {
    month: style,
    year: style === 'short' ? '2-digit' : 'numeric',
    timeZone: 'UTC',
  }).format(date)
}
