/**
 * WeeklyMetricsTable Component
 * One organization's counts per week, newest week first. Not a CRUD list (no
 * fetch, paging or actions of its own), so it uses antd `Table` directly
 * rather than `EntityList`, like `DrawsPerMonthTable`.
 */

import { useTranslation } from 'react-i18next'
import { Table } from 'antd'
import type { TableColumnsType } from 'antd'
import { METRIC_LABELS, formatWeek } from '../../utils'
import type { OrganizationMetricsRow } from '../../utils'

/** Props for {@link WeeklyMetricsTable}. */
interface WeeklyMetricsTableProps {
  organization: OrganizationMetricsRow
}

/**
 * Renders one row per week and one column per event type.
 * @param props - Component props.
 * @param props.organization - The organization's figures.
 * @returns The table.
 */
export function WeeklyMetricsTable({ organization }: WeeklyMetricsTableProps) {
  const { t, i18n } = useTranslation('shared')
  const { weekStarts, minGroupSize, metrics } = organization
  const rows = weekStarts.map((monday, index) => ({ monday, index })).reverse()

  /**
   * Labels a week; the newest one is still running.
   * @param monday - The week's Monday.
   * @param row - The table row.
   * @param row.index - The week's position in the series.
   * @returns The week label.
   */
  function renderWeek(monday: string, { index }: { index: number }) {
    const week = formatWeek(monday, i18n.language)
    return index === weekStarts.length - 1
      ? t('platform_metrics.organizations.current_week', { week })
      : week
  }

  const columns: TableColumnsType<(typeof rows)[number]> = [
    {
      title: t('platform_metrics.organizations.week_from'),
      dataIndex: 'monday',
      key: 'monday',
      render: renderWeek,
    },
    ...METRIC_LABELS.map(({ eventType, labelKey }) => ({
      title: t(labelKey),
      key: eventType,
      align: 'right' as const,
      render: function (_: unknown, { index }: { index: number }) {
        const count = metrics[eventType]?.weeks[index]
        return count === null
          ? t('platform_metrics.organizations.below', { limit: minGroupSize })
          : (count ?? 0)
      },
    })),
  ]

  return (
    <Table size="small" rowKey="monday" columns={columns} dataSource={rows} pagination={false} />
  )
}
