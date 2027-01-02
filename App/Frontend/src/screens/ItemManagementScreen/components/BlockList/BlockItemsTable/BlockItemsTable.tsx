/* eslint-disable jsdoc/require-jsdoc -- terse inline table-column renderers
   below; see BlockAssignmentTable.tsx for the same established pattern. */
/**
 * BlockItemsTable Component
 * Sub-table of a block's assigned items, shown when a BlockList row expands.
 */

import { Table, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { PricesRenderer } from '@shared/components/ListRenderers'
import { useAuth } from '@shared/hooks'
import type { Block } from '@shared/types/block'

const { Text } = Typography

/** Props for {@link BlockItemsTable}. */
export interface BlockItemsTableProps {
  details: Block | undefined
  isFetching: boolean
  /** Selected year; blocks carry prizes of every year. */
  year: number
}

/**
 * Renders the lazy-loaded item assignments for one expanded block row.
 * @param props - Component props.
 * @param props.details - The block's full detail (with item_assignments), once loaded.
 * @param props.isFetching - Whether the detail fetch is still in flight.
 * @param props.year - Only prizes of this year are listed.
 * @returns The sub-table.
 */
export function BlockItemsTable({ details, isFetching, year }: BlockItemsTableProps) {
  const { t } = useTranslation('shared')
  const { user } = useAuth()

  const columns = [
    {
      title: t('items.blocks_management.sub_cols.item_name'),
      dataIndex: ['item', 'name'],
      key: 'itemName',
      render: (name: string) => <Text>{name}</Text>,
    },
    {
      title: t('items.blocks_management.sub_cols.donator'),
      dataIndex: ['item', 'donator', 'name'],
      key: 'donator',
      render: (name: string) => <Text>{name || '-'}</Text>,
    },
    {
      title: t('items.blocks_management.sub_cols.quantity'),
      dataIndex: 'quantity',
      key: 'quantity',
      width: 100,
      render: (quantity: number) => <Text strong>{quantity}</Text>,
    },
    {
      title: t('items.blocks_management.sub_cols.unit_price'),
      dataIndex: ['item', 'unit_price'],
      key: 'unitPrice',
      width: 120,
      render: (price: number) => <PricesRenderer unitPrice={price} currency={user?.currency ?? 'EUR'} />,
    },
  ]

  return (
    <Table
      columns={columns}
      dataSource={(details?.item_assignments ?? []).filter((a) => a.item?.year === year)}
      rowKey="id"
      pagination={false}
      loading={isFetching}
      locale={{ emptyText: t('items.blocks_management.empty_items', { year }) }}
      size="small"
      scroll={{ x: 'max-content' }}
    />
  )
}

export default BlockItemsTable
