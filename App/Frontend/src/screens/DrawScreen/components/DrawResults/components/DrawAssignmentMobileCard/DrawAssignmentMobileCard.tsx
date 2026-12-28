/**
 * DrawAssignmentMobileCard
 * Builds the compact/expanded card content for a single draw assignment,
 * used by DrawResults' `renderMobileCard` prop passed to `EntityList` on
 * mobile viewports (AT-220, finding F-2).
 *
 * Unlike the other migrated lists, DrawResults uses `editMode="inline"` with
 * cell-level editing (`EditableCell`, used by the table's status/delivery
 * method/notes columns). `EditableCell` and its field-specific cells
 * (`StatusCell`, `DeliveryMethodCell`, `NotesCell`) are already
 * table-agnostic — they only need `value`/`record`/`field`/`onUpdate` — so
 * this card reuses them directly instead of adding a card-editing
 * abstraction to `EntityCardList`. Accept/reject for a pending change
 * request is already wired generically via EntityList's `additionalActions`
 * prop (`PendingChangeActions`), so it appears in the card's action row for
 * free.
 */

import { Space, Typography } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import { formatCurrency } from '@shared/utils'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import type { DrawAssignment } from '@shared/types/draw'
import { EditableCell } from '../../../EditableCell'
import { PendingChangeSummary } from '../../PendingChangeSummary'

const { Text } = Typography

/**
 * Context needed to render a draw assignment's mobile card.
 */
export interface DrawAssignmentMobileCardContext {
  t: TFunction
  currency: string
  deliveryMethods: string[]
  /** Undefined renders the editable fields read-only (read-only draws permission, AT-353). */
  handleUpdateAssignment?: (
    record: DrawAssignment,
    field: keyof DrawAssignment,
    value: string
  ) => Promise<void>
}

/**
 * Builds the compact and expanded card content for a draw assignment record.
 * @param record - The draw assignment to render.
 * @param context - Translation function, known delivery methods, and the
 * inline-update handler shared with the desktop table's `EditableCell`s.
 * @returns Compact (day, item, winner) and expanded (address, editable
 * status/delivery method/notes, block, pending change) JSX.
 */
export function renderDrawAssignmentMobileCard(
  record: DrawAssignment,
  context: DrawAssignmentMobileCardContext
): EntityCardRenderResult {
  const { t, currency, deliveryMethods, handleUpdateAssignment } = context

  return {
    compact: (
      <Space align="start">
        <CalendarOutlined />
        <div style={{ minWidth: 0 }}>
          <div>
            <Text strong>{t('draw.results.col_day_val', { day: record.day })}</Text>
            <Text type="secondary">{` · ${record.item_name}`}</Text>
          </div>
          <Space size="small">
            <Text type="secondary" style={{ fontSize: '0.85em' }}>
              {record.winning_number ? `#${record.winning_number}` : '-'}
            </Text>
            <Text type="secondary" style={{ fontSize: '0.85em' }}>
              {record.customer_name || '-'}
            </Text>
          </Space>
        </div>
      </Space>
    ),
    expanded: (
      <Space orientation="vertical" size="small" style={{ width: '100%' }}>
        {record.customer_address && <Text>{record.customer_address}</Text>}
        {record.item_value != null && (
          <Text type="secondary">{formatCurrency(record.item_value, currency)}</Text>
        )}
        <Space size="small">
          <Text type="secondary">{`${t('draw.results.col_status')}:`}</Text>
          <EditableCell
            value={record.status}
            record={record}
            field="status"
            onUpdate={handleUpdateAssignment}
          />
        </Space>
        <Space size="small">
          <Text type="secondary">{`${t('draw.results.col_delivery_method')}:`}</Text>
          <EditableCell
            value={record.delivery_method}
            record={record}
            field="delivery_method"
            onUpdate={handleUpdateAssignment}
            options={deliveryMethods}
          />
        </Space>
        <div style={{ width: '100%' }}>
          <Text type="secondary">{`${t('draw.results.col_notes')}:`}</Text>
          <EditableCell
            value={record.notes}
            record={record}
            field="notes"
            onUpdate={handleUpdateAssignment}
          />
        </div>
        {record.block_id && (
          <Text type="secondary">{`${t('draw.results.col_block')}: #${record.block_id}`}</Text>
        )}
        <PendingChangeSummary record={record} t={t} />
      </Space>
    ),
  }
}

/**
 * Curries {@link renderDrawAssignmentMobileCard} into the `(record) => ...`
 * shape `EntityList`'s `renderMobileCard` prop expects, keeping the call
 * site in `DrawResults.tsx` to a single line.
 * @param context - Translation function, known delivery methods, and the
 * inline-update handler shared with the desktop table's `EditableCell`s.
 * @returns A function suitable for `EntityList`'s `renderMobileCard` prop.
 */
export function createDrawAssignmentMobileCardRenderer(context: DrawAssignmentMobileCardContext) {
  return (record: DrawAssignment) => renderDrawAssignmentMobileCard(record, context)
}
