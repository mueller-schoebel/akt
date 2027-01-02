/**
 * ItemList Component (EntityList-based)
 * Displays a list of items with search, pagination, and CRUD operations
 */

import { Space, Typography } from 'antd'
import { GiftOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import type { ColumnsType } from 'antd/lib/table'
import { itemService } from '@shared/services/item'
import { PricesRenderer, BlocksRenderer } from '@shared/components/ListRenderers'
import { DrawLockedAlert } from '@shared/components/DrawLockedAlert'
import { DonatorLogoAvatar } from '@shared/components/DonatorLogoAvatar'
import type { Item } from '@shared/types'
import { useYear } from '@shared/context'
import { useYearHasDraw, useAuth, usePermission } from '@shared/hooks'
import { ItemForm } from '../ItemForm'
import EntityList from '@components/EntityList/EntityList'
import { renderItemMobileCard } from './components'

const { Text } = Typography

/**
 * ItemList Component - Displays list of items with search, pagination, and CRUD operations
 * Uses the generic EntityList component for consistent UI/UX. Locks create/edit/delete
 * once the current year already has a draw, or while that check is still loading
 * (AT-146) — the backend enforces the same rule, this only drives the proactive UI
 * lock and avoids flashing the unlocked state before it flips to locked.
 * @returns Item list component with search, pagination, and operations
 */
export function ItemList() {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()
  const { hasDraw, isLoading: isDrawStatusLoading } = useYearHasDraw(currentYear)
  const { user } = useAuth()
  const canWrite = usePermission('items', 'write') // AT-353: read-only users get no write actions
  const locksManagement = hasDraw || isDrawStatusLoading || !canWrite

  /**
   * Formats raffle period as date range string
   * @param item - The item with raffle period information
   * @returns Formatted date range string
   */
  const formatRafflePeriod = (item: Item) => {
    const start = item.raffle_start_day.toString().padStart(2, '0')
    const end = item.raffle_end_day.toString().padStart(2, '0')
    return t('items.raffle_period_format', { start, end, year: item.year })
  }
  // Table columns
  const columns: ColumnsType<Item> = [
    {
      title: t('common.name'),
      key: 'name',
      width: 200,
      /**
       * Renders item name with gift icon
       * @param _ - The name value (unused, read from record)
       * @param record - The item record containing name
       * @returns Styled name display with icon
       */
      render: (_, record) => (
        <Space>
          <GiftOutlined />
          <Text strong>{record.name}</Text>
        </Space>
      ),
      // Sorted server-side (AT-148) — `sorter: true` tells antd to leave
      // ordering to us; matches ITEM_SORTABLE_FIELDS['name'] on the backend.
      sorter: true,
    },
    {
      title: t('items.form.quantity_label'),
      dataIndex: 'quantity',
      key: 'quantity',
      width: 100,
      /**
       * Renders item quantity value
       * @param quantity - The item quantity number
       * @returns Quantity display element
       */
      render: (quantity: number) => (
        <div>
          <Text strong>{quantity}</Text>
        </div>
      ),
      sorter: true,
    },
    {
      title: t('items.form.donator_label'),
      key: 'donator_name',
      width: 180,
      /**
       * Renders donator name or ID for the item
       * @param _ - The donator value (unused, read from record)
       * @param record - The item record containing donator info
       * @returns Donator name or ID display
       */
      render: (_, record) => (
        <Space size="small">
          {record.donator && (
            <DonatorLogoAvatar
              donatorId={record.donator.id}
              hasLogo={record.donator.has_logo}
              size={20}
            />
          )}
          <Text>{record.donator?.name || `ID: ${record.donator_id}`}</Text>
        </Space>
      ),
      sorter: true,
    },
    {
      title: t('common.raffle_period'),
      key: 'raffle_start_day',
      width: 180,
      /**
       * Renders raffle period as formatted date range
       * @param _ - The raffle period value (unused, read from record)
       * @param record - The item record containing raffle dates
       * @returns Formatted date range display
       */
      render: (_, record) => <Text>{formatRafflePeriod(record)}</Text>,
      sorter: true,
    },
    {
      title: t('items.form.unit_price_label'),
      key: 'unit_price',
      width: 130,
      /**
       * Renders item unit price using PricesRenderer component
       * @param _ - The unit price value (unused, read from record)
       * @param record - The item record containing unit price
       * @returns Formatted price display
       */
      render: (_, record) => <PricesRenderer unitPrice={record.unit_price} currency={user?.currency ?? 'EUR'} />,
      sorter: true,
    },
    {
      title: t('common.blocks'),
      key: 'blocks',
      width: 250,
      /**
       * Renders block assignments for the item using BlocksRenderer
       * @param _ - The blocks value (unused, read from record)
       * @param record - The item record containing block assignments
       * @returns BlocksRenderer component displaying assigned blocks\n
       */
      render: (_, record) => (
        <BlocksRenderer
          allOnOneDay={record.raffle_as_single_block}
          blocks={record.block_assignments?.map((ba) => ({
            id: ba.id,
            block_name: ba.block_name || t('renderers.blocks.fallback_name', { id: ba.block_id }),
            quantity: ba.quantity,
          }))}
        />
      ),
    },
    {
      title: t('common.notes'),
      dataIndex: 'notes',
      key: 'notes',
      width: 200,
      ellipsis: true,
      /**
       * Renders item notes, or a dash placeholder when empty
       * @param notes - The item's notes text
       * @returns Notes display element
       */
      render: (notes: string | undefined) => notes || <Text type="secondary">-</Text>,
    },
  ]

  return (
    <>
      {hasDraw && <DrawLockedAlert message={t('items.locked_banner')} />}
      <EntityList<Item>
        title={t('items.title')}
        entityNameSingular={t('items.entity_name_singular')}
        entityNamePlural={t('items.entity_name_plural')}
        description={(year) => t('items.description', { year })}
        service={itemService}
        entitiesKey="items"
        describeDelete={(item) => ({ name: item.name, consequence: t('delete_consequences.item') })}
        columns={columns}
        FormComponent={ItemForm}
        formEntityPropName="item"
        useYearFilter={true}
        currentYear={currentYear}
        modalWidth={1000}
        hideCreateButton={locksManagement}
        hideEditAction={locksManagement}
        hideDeleteAction={locksManagement}
        renderMobileCard={(record) =>
          renderItemMobileCard(record, { t, currency: user?.currency ?? 'EUR' })
        }
      />
    </>
  )
}
