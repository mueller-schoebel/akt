/**
 * CustomerMobileCard
 * Builds the compact/expanded card content for a single customer, used by
 * CustomerList's `renderMobileCard` prop passed to `EntityList` on mobile
 * viewports.
 */

import { Space, Typography } from 'antd'
import type { TFunction } from 'i18next'
import { UserOutlined } from '@ant-design/icons'
import {
  ContactRenderer,
  AddressRenderer,
  WinningNumbersRenderer,
} from '@shared/components/ListRenderers'
import { CustomerOriginTag } from '@shared/components/CustomerOriginTag'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import type { Customer } from '@shared/types'
import { HelpTooltip } from '@components/HelpTooltip'

const { Text } = Typography

/**
 * Record-scoped handlers needed to render a customer's mobile card.
 */
export interface CustomerMobileCardHandlers {
  /** Translation function for the field captions. */
  t: TFunction
  /** Omitted for read-only users (AT-353): no inline add control. */
  onAddWinningNumber?: (customer: Customer, number: number) => void | Promise<void>
  /** Omitted for read-only users (AT-353): numbers can't be removed. */
  onRemoveWinningNumber?: (winningNumberId: number) => void
}

/**
 * Builds the compact and expanded card content for a customer record.
 * @param record - The customer to render.
 * @param handlers - Winning-number handlers, scoped to the current customer
 *   by the caller. Pending-contact-change actions are rendered separately by
 *   `EntityCardList` via the `additionalActions` prop, not here.
 * @returns Compact and expanded JSX for the customer's mobile card.
 */
export function renderCustomerMobileCard(
  record: Customer,
  handlers: CustomerMobileCardHandlers
): EntityCardRenderResult {
  const { t, onAddWinningNumber, onRemoveWinningNumber } = handlers

  return {
    compact: (
      <Space>
        <UserOutlined />
        <div>
          <div>
            <Text strong>{`${record.first_name} ${record.last_name}`}</Text>
          </div>
          <Text type="secondary" style={{ fontSize: '0.85em' }}>
            {record.email}
          </Text>
          <div>
            <CustomerOriginTag origin={record.data_origin} />
          </div>
        </div>
      </Space>
    ),
    expanded: (
      <Space orientation="vertical" size="small" style={{ width: '100%' }}>
        <ContactRenderer email={record.email} phone={record.phone} />
        <AddressRenderer
          street={record.street}
          city={record.city}
          postalCode={record.postal_code}
        />
        <Text type="secondary">
          {t('customers.data_origin')} <HelpTooltip helpKey="help.customers.dataOrigin" />{' '}
          <CustomerOriginTag origin={record.data_origin} />
        </Text>
        <Text type="secondary">
          {t('common.winning_numbers')} <HelpTooltip helpKey="help.customers.winningNumbers" />
        </Text>
        <WinningNumbersRenderer
          winningNumbers={record.winning_numbers}
          onRemove={onRemoveWinningNumber}
          onAdd={
            onAddWinningNumber
              ? async (number) => {
                  await onAddWinningNumber(record, number)
                }
              : undefined
          }
        />
        {record.notes && <Text>{record.notes}</Text>}
      </Space>
    ),
  }
}
