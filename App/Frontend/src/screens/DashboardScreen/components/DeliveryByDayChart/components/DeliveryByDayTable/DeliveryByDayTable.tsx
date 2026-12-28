/**
 * DeliveryByDayTable Component
 * The delivery chart's figures as a read-only table (#1098): its accessible
 * text alternative. Not a CRUD list (no fetch, paging, or actions of its own),
 * so it uses antd `Table` directly rather than `EntityList`.
 */

import { useTranslation } from 'react-i18next'
import { Table, Typography } from 'antd'
import type { TableColumnsType } from 'antd'
import type { AssignmentStatus, DeliveryDay } from '@shared/types'
import { ASSIGNMENT_STATUSES } from '../../../../utils'
import { hasUnits, sumByStatus } from '../../utils'

const { Text } = Typography

/** Props for {@link DeliveryByDayTable}. */
interface DeliveryByDayTableProps {
  /** Units per door day and status (all 24 days). */
  days: DeliveryDay[]
}

/**
 * Renders the door days that have units, one column per status, with a total row.
 * @param props - Component props.
 * @param props.days - Units per door day and status.
 * @returns The table.
 */
export function DeliveryByDayTable({ days }: DeliveryByDayTableProps) {
  const { t } = useTranslation('shared')
  const rows = days.filter(hasUnits)
  const totals = sumByStatus(days)

  const columns: TableColumnsType<DeliveryDay> = [
    { title: t('dashboard.delivery_by_day.day'), dataIndex: 'day', key: 'day' },
    ...ASSIGNMENT_STATUSES.map((status: AssignmentStatus) => ({
      title: t(`dashboard.fulfillment.status.${status}`),
      dataIndex: status,
      key: status,
      align: 'right' as const,
    })),
  ]

  return (
    <Table<DeliveryDay>
      size="small"
      rowKey="day"
      columns={columns}
      dataSource={rows}
      pagination={false}
      summary={function () {
        return (
          <Table.Summary.Row>
            <Table.Summary.Cell index={0}>
              <Text strong>{t('dashboard.delivery_by_day.total')}</Text>
            </Table.Summary.Cell>
            {ASSIGNMENT_STATUSES.map((status, index) => (
              <Table.Summary.Cell key={status} index={index + 1} align="right">
                <Text strong>{totals[status]}</Text>
              </Table.Summary.Cell>
            ))}
          </Table.Summary.Row>
        )
      }}
    />
  )
}
