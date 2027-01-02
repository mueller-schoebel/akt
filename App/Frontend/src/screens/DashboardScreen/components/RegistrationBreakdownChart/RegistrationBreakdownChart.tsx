/**
 * RegistrationBreakdownChart Component
 * Horizontal bar chart comparing PWA-registered vs. paper-only customers.
 */

import { useTranslation } from 'react-i18next'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Card, Empty } from 'antd'
import { theme } from '@shared/styles'
import {
  axisLineStroke,
  axisTick,
  gridStroke,
  tooltipContentStyle,
  tooltipCursor,
  tooltipTextStyle,
} from '@shared/styles/chartStyles'

const { colors } = theme
import type { RegistrationBreakdown } from '@shared/types'
import { HelpTooltip } from '@components/HelpTooltip'

/** Props for {@link RegistrationBreakdownChart}. */
export interface RegistrationBreakdownChartProps {
  data: RegistrationBreakdown
}

/**
 * Renders a horizontal bar chart of PWA vs. paper customer registrations.
 * @param props - Component props.
 * @param props.data - The pwa/paper counts to chart.
 * @returns The chart card.
 */
export function RegistrationBreakdownChart({ data }: RegistrationBreakdownChartProps) {
  const { t } = useTranslation('shared')
  const isEmpty = data.pwa === 0 && data.paper === 0

  const chartData = [
    { name: t('dashboard.registration.pwa'), count: data.pwa },
    { name: t('dashboard.registration.paper'), count: data.paper },
  ]

  return (
    <Card
      title={
        <>
          {t('dashboard.registration.title')} <HelpTooltip helpKey="help.dashboard.registrations" />
        </>
      }
    >
      {isEmpty ? (
        <Empty description={t('dashboard.no_data')} />
      ) : (
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={chartData} layout="vertical" margin={{ left: 24 }}>
            <CartesianGrid stroke={gridStroke} strokeDasharray="3 3" horizontal={false} />
            <XAxis type="number" allowDecimals={false} tick={axisTick} stroke={axisLineStroke} />
            <YAxis
              type="category"
              dataKey="name"
              width={110}
              tick={axisTick}
              stroke={axisLineStroke}
            />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipTextStyle}
              itemStyle={tooltipTextStyle}
              cursor={tooltipCursor}
            />
            <Legend />
            <Bar
              dataKey="count"
              name={t('dashboard.registration.customers')}
              fill={colors.chartPrimary}
              radius={[0, 4, 4, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      )}
    </Card>
  )
}

export default RegistrationBreakdownChart
