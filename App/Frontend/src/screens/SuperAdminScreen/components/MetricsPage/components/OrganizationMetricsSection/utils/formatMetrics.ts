import type { TFunction } from 'i18next'
import type { MetricSeries } from '@shared/types'

/**
 * Formats a series' total. With withheld weeks the exact total is unknown, so
 * the lower bound is shown: a withheld week holds at least one event.
 * @param series - The event type's series; missing means no events.
 * @param t - Translation function.
 * @returns The total or `at least n`.
 */
export function formatSeriesTotal(series: MetricSeries | undefined, t: TFunction): string {
  if (!series) return '0'
  if (series.total !== null) return String(series.total)
  const count = series.weeks.reduce<number>((sum, week) => sum + (week ?? 1), 0)
  return t('platform_metrics.organizations.at_least', { count })
}

/**
 * Formats a week by its Monday.
 * @param monday - ISO date (`YYYY-MM-DD`, UTC).
 * @param locale - A BCP 47 locale, e.g. the active i18n language.
 * @returns The localized date.
 */
export function formatWeek(monday: string, locale: string): string {
  return new Intl.DateTimeFormat(locale, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${monday}T00:00:00Z`))
}
