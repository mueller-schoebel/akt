/**
 * Turns the year-progress KPIs into the cards of the dashboard's KPI row (#1097).
 */

import type { ReactNode } from 'react'
import type { TFunction } from 'i18next'
import { Progress, Typography } from 'antd'
import type { DashboardProgress } from '@shared/types'
import { formatCurrency } from '@shared/utils'

const { Text } = Typography

/** Shown instead of a value whose denominator is 0 or that has no data yet. */
const NO_VALUE = '–'

/** Everything one KPI card shows. */
interface KpiCardData {
  key: string
  title: string
  value: string | number
  suffix?: string
  footer: ReactNode
}

/**
 * The "prizes drawn" card: units with a winner out of all units in the draw.
 * @param p - The year's KPIs.
 * @param t - Translation function.
 * @returns The card's data.
 */
function drawnCard(p: DashboardProgress, t: TFunction): KpiCardData {
  const title = t('dashboard.progress.drawn')
  if (!p.has_draw) {
    return {
      key: 'drawn',
      title,
      value: NO_VALUE,
      footer: <Text type="secondary">{t('dashboard.progress.no_draw')}</Text>,
    }
  }
  const total = p.drawn_units + p.unassigned_units
  const percent = total > 0 ? Math.round((p.drawn_units / total) * 100) : 0
  return {
    key: 'drawn',
    title,
    value: p.drawn_units,
    suffix: t('dashboard.progress.drawn_suffix', { total }),
    footer: (
      <>
        <Progress
          percent={percent}
          size="small"
          aria-label={t('dashboard.progress.drawn_progress_label')}
        />
        {p.unassigned_units > 0 && (
          <Text type="secondary">
            {t('dashboard.progress.unassigned', { count: p.unassigned_units })}
          </Text>
        )}
      </>
    ),
  }
}

/**
 * The delivery-rate card: delivered units / units with a winner, or "–" if none has a winner.
 * @param p - The year's KPIs.
 * @param t - Translation function.
 * @returns The card's data.
 */
function deliveryCard(p: DashboardProgress, t: TFunction): KpiCardData {
  const title = t('dashboard.progress.delivery_rate')
  if (p.delivery_rate === null) {
    return {
      key: 'delivery',
      title,
      value: NO_VALUE,
      footer: <Text type="secondary">{t('dashboard.progress.no_winners')}</Text>,
    }
  }
  const detail = t('dashboard.progress.delivery_detail', {
    delivered: p.delivered_units,
    drawn: p.drawn_units,
  })
  return {
    key: 'delivery',
    title,
    value: Math.round(p.delivery_rate * 100),
    suffix: '%',
    footer: <Text type="secondary">{detail}</Text>,
  }
}

/**
 * Builds the five KPI cards: prizes, units, value, prizes drawn, delivery rate.
 * @param p - The year's KPIs.
 * @param t - Translation function.
 * @param currency - The organization's ISO 4217 currency code.
 * @returns The cards in display order.
 */
export function buildKpiCards(p: DashboardProgress, t: TFunction, currency: string): KpiCardData[] {
  return [
    {
      key: 'items',
      title: t('dashboard.progress.items'),
      value: p.item_count,
      footer: <Text type="secondary">{t('dashboard.progress.items_hint')}</Text>,
    },
    {
      key: 'units',
      title: t('dashboard.progress.units'),
      value: p.unit_count,
      footer: <Text type="secondary">{t('dashboard.progress.units_hint')}</Text>,
    },
    {
      key: 'value',
      title: t('dashboard.progress.value'),
      value: formatCurrency(p.total_value, currency),
      footer: <Text type="secondary">{t('dashboard.progress.value_hint')}</Text>,
    },
    drawnCard(p, t),
    deliveryCard(p, t),
  ]
}
