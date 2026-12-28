/**
 * DrawsPerMonthChart Component
 * Bar chart of the draws started per calendar month over the last 12 months,
 * platform-wide and without demo organizations (#1099, spec P2). A single
 * platform total per month, never a per-organization value.
 */

import { useTranslation } from 'react-i18next'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, Collapse, Empty } from 'antd'
import { theme } from '@shared/styles'
import {
  axisLineStroke,
  axisTick,
  gridStroke,
  tooltipContentStyle,
  tooltipCursor,
  tooltipTextStyle,
} from '@shared/styles/chartStyles'
import type { UsageStatsDrawsPerMonth } from '@shared/types'
import { DrawsPerMonthTable } from './components'
import { formatMonth } from './utils'

const { colors } = theme

/** Props for {@link DrawsPerMonthChart}. */
interface DrawsPerMonthChartProps {
  /** Draws per month, the last 12 months, oldest first. */
  months: UsageStatsDrawsPerMonth[]
}

/**
 * Renders the draws-per-month bar chart with a collapsible table of the figures.
 * @param props - Component props.
 * @param props.months - Draws per month.
 * @returns The chart card, or an empty state when no draw was started.
 */
export function DrawsPerMonthChart({ months }: DrawsPerMonthChartProps) {
  const { t, i18n } = useTranslation('shared')
  const title = t('usage_stats.draws_per_month.title')
  const total = months.reduce((sum, month) => sum + month.count, 0)

  if (total === 0) {
    return (
      <Card title={title}>
        <Empty description={t('usage_stats.draws_per_month.empty')} />
      </Card>
    )
  }

  const max = Math.max(...months.map((month) => month.count))
  const chartData = months.map((month) => ({
    label: formatMonth(month.month, i18n.language, 'short'),
    longLabel: formatMonth(month.month, i18n.language, 'long'),
    count: month.count,
  }))

  return (
    <Card title={title}>
      <div role="img" aria-label={t('usage_stats.draws_per_month.summary', { total, max })}>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={chartData}>
            <CartesianGrid stroke={gridStroke} strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="label" interval={0} tick={axisTick} stroke={axisLineStroke} />
            <YAxis allowDecimals={false} tick={axisTick} stroke={axisLineStroke} />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipTextStyle}
              itemStyle={tooltipTextStyle}
              cursor={tooltipCursor}
              labelFormatter={(_, payload) => payload?.[0]?.payload?.longLabel ?? ''}
            />
            <Bar
              dataKey="count"
              name={t('usage_stats.draws_per_month.draws')}
              fill={colors.chartPrimary}
              radius={[4, 4, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <Collapse
        ghost
        size="small"
        items={[
          {
            key: 'table',
            label: t('usage_stats.draws_per_month.show_table'),
            children: <DrawsPerMonthTable months={months} />,
          },
        ]}
      />
    </Card>
  )
}
