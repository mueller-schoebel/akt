/**
 * DeliveryByDayChart Component
 * Stacked bar chart of prize units per Advent door day (1-24) by delivery
 * status (#1098, spec O4): where are prizes still open or problematic?
 * Loads its own data, so it has its own loading, error, and empty states.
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
import { Alert, Card, Collapse, Empty, Typography } from 'antd'
import { translateApiError } from '@shared/utils'
import {
  axisLineStroke,
  axisTick,
  gridStroke,
  tooltipContentStyle,
  tooltipCursor,
  tooltipTextStyle,
} from '@shared/styles/chartStyles'
import { ASSIGNMENT_STATUSES, STATUS_COLORS } from '../../utils'
import { DeliveryByDayTable } from './components'
import { useDeliveryByDay } from './hooks'
import { sumByStatus } from './utils'

const { Text } = Typography

/** Props for {@link DeliveryByDayChart}. */
interface DeliveryByDayChartProps {
  /** The tombola year to show. */
  year: number
}

/**
 * Renders the delivery-status-per-door-day chart for one year.
 * @param props - Component props.
 * @param props.year - The tombola year.
 * @returns The chart card, a loading card, an error alert, or an empty state.
 */
export function DeliveryByDayChart({ year }: DeliveryByDayChartProps) {
  const { t } = useTranslation('shared')
  const { data, loading, error } = useDeliveryByDay(year)
  const title = t('dashboard.delivery_by_day.title')

  if (error) {
    const text = translateApiError(error, t('dashboard.delivery_by_day.load_error'))
    return <Alert title={text} type="error" showIcon />
  }

  if (loading || !data) {
    return <Card title={title} loading />
  }

  if (!data.has_draw) {
    return (
      <Card title={title}>
        <Empty description={t('dashboard.delivery_by_day.no_draw', { year })} />
      </Card>
    )
  }

  const totals = sumByStatus(data.days)
  const summary = t('dashboard.delivery_by_day.summary', totals)

  return (
    <Card title={title}>
      <div role="img" aria-label={summary}>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={data.days}>
            <CartesianGrid stroke={gridStroke} strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="day" interval={0} tick={axisTick} stroke={axisLineStroke} />
            <YAxis allowDecimals={false} tick={axisTick} stroke={axisLineStroke} />
            <Tooltip
              contentStyle={tooltipContentStyle}
              labelStyle={tooltipTextStyle}
              itemStyle={tooltipTextStyle}
              cursor={tooltipCursor}
              labelFormatter={(day) => t('dashboard.delivery_by_day.day_label', { day })}
            />
            <Legend
              formatter={(value: string) => <span style={tooltipTextStyle}>{value}</span>}
            />
            {ASSIGNMENT_STATUSES.map((status) => (
              <Bar
                key={status}
                dataKey={status}
                stackId="status"
                name={t(`dashboard.fulfillment.status.${status}`)}
                fill={STATUS_COLORS[status]}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      {data.unassigned_units > 0 && (
        <Text type="secondary">
          {t('dashboard.delivery_by_day.unassigned', { count: data.unassigned_units })}
        </Text>
      )}
      <Collapse
        ghost
        size="small"
        items={[
          {
            key: 'table',
            label: t('dashboard.delivery_by_day.show_table'),
            children: <DeliveryByDayTable days={data.days} />,
          },
        ]}
      />
    </Card>
  )
}
