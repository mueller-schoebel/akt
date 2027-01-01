/**
 * getCustomerColumns
 * Column definitions of the customer table.
 */

import { Space, Typography } from 'antd'
import { UserOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/lib/table'
import type { TFunction } from 'i18next'
import { HelpTooltip } from '@components/HelpTooltip'
import { CustomerOriginTag } from '@shared/components/CustomerOriginTag'
import {
  ContactRenderer,
  AddressRenderer,
  WinningNumbersRenderer,
} from '@shared/components/ListRenderers'
import type { Customer } from '@shared/types'

const { Text } = Typography

interface CustomerColumnsConfig {
  t: TFunction
  /** Omitted for read-only users (AT-353): no inline add control. */
  onAddWinningNumber?: (customer: Customer, number: number) => Promise<void>
  /** Omitted for read-only users (AT-353): numbers can't be removed. */
  onRemoveWinningNumber?: (winningNumberId: number) => void
}

/**
 * Builds the columns of the customer table.
 * @param config - Translation function and winning-number handlers.
 * @param config.t - Translation function.
 * @param config.onAddWinningNumber - Adds a number to a customer; omit for read-only users.
 * @param config.onRemoveWinningNumber - Removes a number; omit for read-only users.
 * @returns The column definitions.
 */
export function getCustomerColumns({
  t,
  onAddWinningNumber,
  onRemoveWinningNumber,
}: CustomerColumnsConfig): ColumnsType<Customer> {
  return [
    {
      title: t('common.name'),
      key: 'name',
      width: 200,
      /**
       * Renders the full name with a user icon.
       * @param _ - Unused (read from record).
       * @param record - The customer.
       * @returns The cell content.
       */
      render: (_, record) => (
        <Space>
          <UserOutlined />
          <Text strong>{`${record.first_name} ${record.last_name}`}</Text>
        </Space>
      ),
      // Sorted server-side (AT-148) — matches CUSTOMER_SORTABLE_FIELDS['name'] on the backend.
      sorter: true,
    },
    {
      title: t('common.contact'),
      key: 'email',
      width: 200,
      /**
       * Renders email and phone.
       * @param _ - Unused (read from record).
       * @param record - The customer.
       * @returns The cell content.
       */
      render: (_, record) => <ContactRenderer email={record.email} phone={record.phone} />,
      // Sorted server-side (AT-148 follow-up) by email — matches
      // CUSTOMER_SORTABLE_FIELDS['email'] on the backend.
      sorter: true,
    },
    {
      title: t('common.address'),
      key: 'city',
      width: 220,
      /**
       * Renders the postal address.
       * @param _ - Unused (read from record).
       * @param record - The customer.
       * @returns The cell content.
       */
      render: (_, record) => (
        <AddressRenderer
          street={record.street}
          city={record.city}
          postalCode={record.postal_code}
        />
      ),
      // Sorted server-side (AT-148 follow-up) by city — matches
      // CUSTOMER_SORTABLE_FIELDS['city'] on the backend.
      sorter: true,
    },
    {
      title: (
        <>
          {t('customers.data_origin')} <HelpTooltip helpKey="help.customers.dataOrigin" />
        </>
      ),
      key: 'data_origin',
      width: 180,
      /**
       * Renders who created the customer.
       * @param _ - Unused (read from record).
       * @param record - The customer.
       * @returns The cell content.
       */
      render: (_, record) => <CustomerOriginTag origin={record.data_origin} />,
    },
    {
      title: (
        <>
          {t('common.winning_numbers')} <HelpTooltip helpKey="help.customers.winningNumbers" />
        </>
      ),
      key: 'winning_numbers',
      width: 250,
      /**
       * Renders the year's winning numbers with their actions.
       * @param _ - Unused (read from record).
       * @param record - The customer.
       * @returns The cell content.
       */
      render: (_, record) => (
        <WinningNumbersRenderer
          winningNumbers={record.winning_numbers}
          onRemove={onRemoveWinningNumber}
          onAdd={onAddWinningNumber && ((number) => onAddWinningNumber(record, number))}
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
       * Renders the notes, or a dash.
       * @param notes - The notes.
       * @returns The cell content.
       */
      render: (notes) => notes || <Text type="secondary">-</Text>,
      // Sorted server-side (AT-148 follow-up) — matches
      // CUSTOMER_SORTABLE_FIELDS['notes'] on the backend (Task 1).
      sorter: true,
    },
  ]
}
