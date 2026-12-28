/**
 * DeliveryMethodBreakdownChart Component
 * Bar chart of units (Stück) with a winner by delivery method (#1107).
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

/** Props for {@link DeliveryMethodBreakdownChart}. */
export interface DeliveryMethodBreakdownChartProps {
  data: Record<string, number>
}

/**
 * A fixed-order categorical palette. Delivery methods are alphabetically
 * sorted before assignment, so a method's color stays stable across
 * re-renders regardless of its count — never assigned by rank.
 */
const CATEGORICAL_COLORS = [colors.chartPrimary, colors.info, colors.success, colors.warning]

/**
 * Renders a bar chart of units with a winner grouped by delivery method.
 * @param props - Component props.
 * @param props.data - Counts keyed by delivery method (e.g. "Versand", "Abholung").
 * @returns The chart card.
 */
export function DeliveryMethodBreakdownChart({ data }: DeliveryMethodBreakdownChartProps) {
  const { t } = useTranslation('shared')
  const methods = Object.keys(data).sort()

  const chartData = methods.map((method) => ({ name: method, count: data[method] }))

  return (
    <Card title={t('dashboard.delivery_method.title')}>
      {methods.length === 0 ? (
        <Empty description={t('dashboard.no_data')} />
      ) : (
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={chartData} margin={{ bottom: 8 }}>
            <CartesianGrid stroke={gridStroke} strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="name" tick={axisTick} stroke={axisLineStroke} />
            <YAxis allowDecimals={false} tick={axisTick} stroke={axisLineStroke} />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipTextStyle}
              itemStyle={tooltipTextStyle}
              cursor={tooltipCursor}
            />
            <Bar
              dataKey="count"
              name={t('dashboard.delivery_method.assignments')}
              radius={[4, 4, 0, 0]}
            >
              {chartData.map((entry, index) => (
                <Cell
                  key={entry.name}
                  fill={CATEGORICAL_COLORS[index % CATEGORICAL_COLORS.length]}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </Card>
  )
}

export default DeliveryMethodBreakdownChart
