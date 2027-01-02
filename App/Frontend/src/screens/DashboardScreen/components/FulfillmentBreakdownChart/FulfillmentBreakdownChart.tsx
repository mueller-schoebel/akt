/**
 * FulfillmentBreakdownChart Component
 * Bar chart of units (Stück) with a winner by fulfillment status (#1107).
 */

import { useTranslation } from 'react-i18next'
import {
  Bar,
  BarChart,
  Cell,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Card, Empty } from 'antd'
import type { AssignmentStatus } from '@shared/types'
import {
  axisLineStroke,
  axisTick,
  gridStroke,
  tooltipContentStyle,
  tooltipCursor,
  tooltipTextStyle,
} from '@shared/styles/chartStyles'
import { STATUS_COLORS, UNKNOWN_STATUS_COLOR } from '../../utils'
import { HelpTooltip } from '@components/HelpTooltip'

/** Props for {@link FulfillmentBreakdownChart}. */
export interface FulfillmentBreakdownChartProps {
  data: Record<string, number>
}

/**
 * Renders a bar chart of units with a winner grouped by fulfillment status.
 * @param props - Component props.
 * @param props.data - Counts keyed by status (offen/verteilt/problem).
 * @returns The chart card.
 */
export function FulfillmentBreakdownChart({ data }: FulfillmentBreakdownChartProps) {
  const { t } = useTranslation('shared')
  const entries = Object.entries(data)

  const chartData = entries.map(([status, count]) => ({
    name: t(`dashboard.fulfillment.status.${status}`, status),
    status,
    count,
  }))

  return (
    <Card
      title={
        <>
          {t('dashboard.fulfillment.title')} <HelpTooltip helpKey="help.draw.status" />
        </>
      }
    >
      {entries.length === 0 ? (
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
            <Bar
              dataKey="count"
              name={t('dashboard.fulfillment.assignments')}
              radius={[0, 4, 4, 0]}
            >
              {chartData.map((entry) => (
                <Cell
                  key={entry.status}
                  fill={STATUS_COLORS[entry.status as AssignmentStatus] ?? UNKNOWN_STATUS_COLOR}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </Card>
  )
}

export default FulfillmentBreakdownChart
