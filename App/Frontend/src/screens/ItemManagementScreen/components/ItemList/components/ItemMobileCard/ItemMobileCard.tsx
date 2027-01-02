/**
 * ItemMobileCard
 * Builds the compact/expanded card content for a single item, used by
 * ItemList's `renderMobileCard` prop passed to `EntityList` on mobile
 * viewports.
 */

import { Space, Typography } from 'antd'
import { GiftOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import { PricesRenderer, BlocksRenderer } from '@shared/components/ListRenderers'
import { DonatorLogoAvatar } from '@shared/components/DonatorLogoAvatar'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import type { Item } from '@shared/types'

const { Text } = Typography

/**
 * Context needed to render an item's mobile card.
 */
export interface ItemMobileCardContext {
  t: TFunction
  currency: string
}

/**
 * Builds the compact and expanded card content for an item record.
 * @param record - The item to render.
 * @param context - Translation function and display currency.
 * @returns Compact (name, donator with logo) and expanded (details) JSX.
 */
export function renderItemMobileCard(
  record: Item,
  context: ItemMobileCardContext
): EntityCardRenderResult {
  const { t, currency } = context
  const start = record.raffle_start_day.toString().padStart(2, '0')
  const end = record.raffle_end_day.toString().padStart(2, '0')

  return {
    compact: (
      <Space align="start">
        <GiftOutlined />
        <div style={{ minWidth: 0 }}>
          <div>
            <Text strong>{record.name}</Text>
            <Text type="secondary">{` × ${record.quantity}`}</Text>
          </div>
          <Space size="small">
            {record.donator && (
              <DonatorLogoAvatar
                donatorId={record.donator.id}
                hasLogo={record.donator.has_logo}
                size={20}
              />
            )}
            <Text type="secondary" style={{ fontSize: '0.85em' }}>
              {record.donator?.name || `ID: ${record.donator_id}`}
            </Text>
          </Space>
        </div>
      </Space>
    ),
    expanded: (
      <Space orientation="vertical" size="small" style={{ width: '100%' }}>
        <Text>{t('items.raffle_period_format', { start, end, year: record.year })}</Text>
        <PricesRenderer unitPrice={record.unit_price} currency={currency} />
        <BlocksRenderer
          allOnOneDay={record.raffle_as_single_block}
          blocks={record.block_assignments?.map((ba) => ({
            id: ba.id,
            block_name: ba.block_name || t('renderers.blocks.fallback_name', { id: ba.block_id }),
            quantity: ba.quantity,
          }))}
        />
        {record.notes && <Text>{record.notes}</Text>}
      </Space>
    ),
  }
}
