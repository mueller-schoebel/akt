/* eslint-disable jsdoc/require-jsdoc */
/**
 * CustomerList Component
 * Displays a list of customers with search, pagination, and CRUD operations
 * Includes winning numbers management
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Space, Typography, App } from 'antd'
import { UserOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/lib/table'
import customerService from '@shared/services/customer/customerService'
import {
  ContactRenderer,
  AddressRenderer,
  WinningNumbersRenderer,
} from '@shared/components/ListRenderers'
import type { Customer } from '@shared/types'
import { useYear } from '@shared/context'
import { usePermission } from '@shared/hooks'
import { eventBus, EVENTS, translateApiError } from '@shared/utils'
import CustomerForm from '../CustomerForm/CustomerForm'
import EntityList from '@components/EntityList/EntityList'
import { HelpTooltip } from '@components/HelpTooltip'
import { PersonExportAction } from '@components/PersonExportAction'
import { PendingContactChangeActions, renderCustomerMobileCard } from './components'

const { Text } = Typography

export default function CustomerList() {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()
  const { message } = App.useApp()
  const [listKey, setListKey] = useState(0)
  // AT-353: read-only customers users see the list without any write action.
  const canWrite = usePermission('customers', 'write')

  const handleAddWinningNumber = async (customer: Customer, number: number) => {
    try {
      await customerService.addWinningNumber(customer.id, { number, year: currentYear })
      message.success(t('customers.winning_number_add_success', { number }))
      setListKey((prev) => prev + 1)
      eventBus.emit(EVENTS.WINNING_NUMBER_ADDED, { customerId: customer.id, year: currentYear })
    } catch (error: unknown) {
      // e.g. winning_number.add_locked_after_draw once the year is drawn (#965)
      message.error(translateApiError(error, t('customers.winning_number_add_error')))
    }
  }

  const handleRemoveWinningNumber = async (winningNumberId: number) => {
    try {
      await customerService.removeWinningNumber(winningNumberId)
      message.success(t('customers.winning_number_remove_success'))
      setListKey((prev) => prev + 1)
      eventBus.emit(EVENTS.WINNING_NUMBER_REMOVED, { winningNumberId })
    } catch (error: unknown) {
      // e.g. winning_number.locked_after_draw once the year is drawn (#965)
      message.error(translateApiError(error, t('customers.winning_number_remove_error')))
    }
  }

  const handleAcceptContactChange = async (customer: Customer) => {
    try {
      await customerService.acceptContactChange(customer.id)
      message.success(t('customers.contact_change_accept_success'))
      setListKey((prev) => prev + 1)
    } catch {
      message.error(t('customers.contact_change_accept_error'))
    }
  }

  const handleRejectContactChange = async (customer: Customer) => {
    try {
      await customerService.rejectContactChange(customer.id)
      message.success(t('customers.contact_change_reject_success'))
      setListKey((prev) => prev + 1)
    } catch {
      message.error(t('customers.contact_change_reject_error'))
    }
  }

  const columns: ColumnsType<Customer> = [
    {
      title: t('common.name'),
      key: 'name',
      width: 200,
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
      render: (_, record) => <ContactRenderer email={record.email} phone={record.phone} />,
      // Sorted server-side (AT-148 follow-up) by email — matches
      // CUSTOMER_SORTABLE_FIELDS['email'] on the backend.
      sorter: true,
    },
    {
      title: t('common.address'),
      key: 'city',
      width: 220,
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
          {t('common.winning_numbers')} <HelpTooltip helpKey="help.customers.winningNumbers" />
        </>
      ),
      key: 'winning_numbers',
      width: 250,
      render: (_, record) => (
        <WinningNumbersRenderer
          winningNumbers={record.winning_numbers}
          onRemove={canWrite ? handleRemoveWinningNumber : undefined}
          onAdd={canWrite ? (number) => handleAddWinningNumber(record, number) : undefined}
        />
      ),
    },
    {
      title: t('common.notes'),
      dataIndex: 'notes',
      key: 'notes',
      width: 200,
      ellipsis: true,
      render: (notes) => notes || <Text type="secondary">-</Text>,
      // Sorted server-side (AT-148 follow-up) — matches
      // CUSTOMER_SORTABLE_FIELDS['notes'] on the backend (Task 1).
      sorter: true,
    },
  ]

  const renderMobileCard = (record: Customer) =>
    renderCustomerMobileCard(
      record,
      canWrite
        ? {
            onAddWinningNumber: handleAddWinningNumber,
            onRemoveWinningNumber: handleRemoveWinningNumber,
          }
        : {}
    )

  return (
    <EntityList<Customer>
      key={listKey}
      title={t('customers.title')}
      entityNameSingular={t('customers.entity_name_singular')}
      entityNamePlural={t('customers.entity_name_plural')}
      description={(year) => t('customers.description', { year })}
      service={{
        getAll: customerService.getAllCustomers,
        delete: customerService.deleteCustomer,
      }}
      entitiesKey="customers"
      columns={columns}
      searchPlaceholder={t('customers.search_placeholder')}
      FormComponent={CustomerForm}
      formEntityPropName="customer"
      modalWidth={600}
      useYearFilter={true}
      currentYear={currentYear}
      hideCreateButton={!canWrite}
      hideEditAction={!canWrite}
      hideDeleteAction={!canWrite}
      additionalActions={(record) => (
        <Space size="small">
          {canWrite && record.pending_contact_change && (
            <PendingContactChangeActions
              pending={record.pending_contact_change}
              acceptLabel={t('customers.accept_contact_change')}
              rejectLabel={t('customers.reject_contact_change')}
              onAccept={() => handleAcceptContactChange(record)}
              onReject={() => handleRejectContactChange(record)}
            />
          )}
          <PersonExportAction kind="customer" personId={record.id} />
        </Space>
      )}
      renderMobileCard={renderMobileCard}
    />
  )
}
