/**
 * DrawsPerMonthTable Component
 * The draws-per-month chart's figures as a read-only table (#1099): its
 * accessible text alternative. Not a CRUD list (no fetch, paging, or actions of
 * its own), so it uses antd `Table` directly rather than `EntityList`.
 */

import { useTranslation } from 'react-i18next'
import { Table, Typography } from 'antd'
import type { TableColumnsType } from 'antd'
import type { UsageStatsDrawsPerMonth } from '@shared/types'
import { formatMonth } from '../../utils'

const { Text } = Typography

/** Props for {@link DrawsPerMonthTable}. */
interface DrawsPerMonthTableProps {
  /** Draws per month, the last 12 months, oldest first. */
  months: UsageStatsDrawsPerMonth[]
}

/**
 * Renders one row per month with its draw count, plus a total row.
 * @param props - Component props.
 * @param props.months - Draws per month.
 * @returns The table.
 */
export function DrawsPerMonthTable({ months }: DrawsPerMonthTableProps) {
  const { t, i18n } = useTranslation('shared')
  const total = months.reduce((sum, month) => sum + month.count, 0)

  /**
   * Renders a month key as a long, localized label.
   * @param month - The `YYYY-MM` month key.
   * @returns The label, e.g. `August 2026`.
   */
  function renderMonth(month: string) {
    return formatMonth(month, i18n.language, 'long')
  }

  const columns: TableColumnsType<UsageStatsDrawsPerMonth> = [
    {
      title: t('usage_stats.draws_per_month.month'),
      dataIndex: 'month',
      key: 'month',
      render: renderMonth,
    },
    {
      title: t('usage_stats.draws_per_month.draws'),
      dataIndex: 'count',
      key: 'count',
      align: 'right',
    },
  ]

  return (
    <Table<UsageStatsDrawsPerMonth>
      size="small"
      rowKey="month"
      columns={columns}
      dataSource={months}
      pagination={false}
      summary={function () {
        return (
          <Table.Summary.Row>
            <Table.Summary.Cell index={0}>
              <Text strong>{t('usage_stats.draws_per_month.total')}</Text>
            </Table.Summary.Cell>
            <Table.Summary.Cell index={1} align="right">
              <Text strong>{total}</Text>
            </Table.Summary.Cell>
          </Table.Summary.Row>
        )
      }}
    />
  )
}
