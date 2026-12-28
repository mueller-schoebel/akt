/** Draw Assignment Columns Configuration — generates column definitions for the draw assignment table. */

import { Space, Tooltip } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { ColumnsType } from 'antd/es/table'
import { formatCurrency } from '@shared/utils'
import { EditableCell } from '../../../EditableCell'
import type { DrawAssignment } from '@shared/types/draw'

/**
 * Generates column definitions for the draw assignment table with sorting and editing capabilities.
 * Lower-priority columns carry `responsive` breakpoints (AT-172) so small screens see day/item/winner/status without scrolling.
 * @param handleUpdateAssignment - Function to call when assignment data is updated. Undefined renders the cells read-only (AT-353).
 * @param deliveryMethods - Array of available delivery methods for selection.
 * @param currency - The currency code to use for formatting item values (e.g., 'EUR', 'USD').
 * @param t - Translation function, passed in from the calling component (this is a plain
 * factory function, not a hook, so it cannot call useTranslation itself).
 * @returns Ant Design table column definitions for DrawAssignment data.
 */
export function getDrawAssignmentColumns(
  handleUpdateAssignment: ((
    record: DrawAssignment, field: keyof DrawAssignment, value: string
  ) => Promise<void>) | undefined,
  deliveryMethods: string[],
  currency: string,
  t: TFunction
): ColumnsType<DrawAssignment> {
  return [
    {
      title: t('draw.results.col_day'),
      dataIndex: 'day',
      key: 'day',
      width: 100,
      sorter: function (a, b) {
        return a.day - b.day
      },
      render: function (day) {
        return (
          <Space>
            <CalendarOutlined />
            {t('draw.results.col_day_val', { day })}
          </Space>
        )
      },
    },
    {
      title: t('draw.results.col_item'),
      dataIndex: 'item_name',
      key: 'item_name',
      width: 200,
      sorter: function (a, b) {
        return a.item_name.localeCompare(b.item_name)
      },
    },
    {
      title: t('draw.results.col_value'),
      dataIndex: 'item_value',
      key: 'item_value',
      width: 100,
      responsive: ['sm'],
      sorter: function (a, b) {
        return (a.item_value || 0) - (b.item_value || 0)
      },
      render: function (value) {
        return value ? formatCurrency(value, currency) : '-'
      },
    },
    {
      title: t('draw.results.col_winning_number'),
      dataIndex: 'winning_number',
      key: 'winning_number',
      width: 120,
      sorter: function (a, b) {
        return (a.winning_number || 0) - (b.winning_number || 0)
      },
      render: function (num) {
        return num ? `#${num}` : '-'
      },
    },
    {
      title: t('draw.results.col_winner'),
      dataIndex: 'customer_name',
      key: 'customer_name',
      width: 150,
      sorter: function (a, b) {
        return (a.customer_name || '').localeCompare(b.customer_name || '')
      },
      render: function (name) {
        return name || '-'
      },
    },
    {
      title: t('draw.results.col_address'),
      dataIndex: 'customer_address',
      key: 'customer_address',
      width: 200,
      responsive: ['lg'],
      ellipsis: true,
      sorter: function (a, b) {
        return (a.customer_address || '').localeCompare(b.customer_address || '')
      },
      render: function (address) {
        return address || '-'
      },
    },
    {
      title: t('draw.results.col_status'),
      dataIndex: 'status',
      key: 'status',
      width: 150,
      filters: [
        { text: t('draw.results.status_open'), value: 'offen' },
        { text: t('draw.results.status_distributed'), value: 'verteilt' },
        { text: t('draw.results.status_problem'), value: 'problem' },
      ],
      onFilter: function (value, record) {
        return record.status === value
      },
      render: function (_, record) {
        return (
          <EditableCell
            value={record.status}
            record={record}
            field="status"
            onUpdate={handleUpdateAssignment}
          />
        )
      },
    },
    {
      title: t('draw.results.col_delivery_method'),
      dataIndex: 'delivery_method',
      key: 'delivery_method',
      width: 180,
      responsive: ['md'],
      sorter: function (a, b) {
        return a.delivery_method.localeCompare(b.delivery_method)
      },
      filters: deliveryMethods.map(function (method) {
        return { text: method, value: method }
      }),
      onFilter: function (value, record) {
        return record.delivery_method === value
      },
      render: function (_, record) {
        return (
          <EditableCell
            value={record.delivery_method}
            record={record}
            field="delivery_method"
            onUpdate={handleUpdateAssignment}
            options={deliveryMethods}
          />
        )
      },
    },
    {
      title: t('draw.results.col_notes'),
      dataIndex: 'notes',
      key: 'notes',
      width: 250,
      responsive: ['lg'],
      ellipsis: true,
      sorter: function (a, b) {
        return (a.notes || '').localeCompare(b.notes || '')
      },
      render: function (_, record) {
        return (
          <EditableCell
            value={record.notes}
            record={record}
            field="notes"
            onUpdate={handleUpdateAssignment}
          />
        )
      },
    },
    {
      title: t('draw.results.col_block'),
      dataIndex: 'block_id',
      key: 'block_id',
      width: 80,
      responsive: ['xl'],
      sorter: function (a, b) {
        return (a.block_id || 0) - (b.block_id || 0)
      },
      render: function (blockId, record) {
        if (!blockId) return '-'
        return (
          <Tooltip title={record.block_name || '-'}>
            <span>{`#${blockId}`}</span>
          </Tooltip>
        )
      },
    },
  ]
}
