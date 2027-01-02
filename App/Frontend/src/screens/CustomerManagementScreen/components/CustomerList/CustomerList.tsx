/* eslint-disable jsdoc/require-jsdoc */
/**
 * CustomerList Component
 * Displays a list of customers with search, pagination, and CRUD operations
 * Includes winning numbers management
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Space, App } from 'antd'
import customerService from '@shared/services/customer/customerService'
import type { Customer } from '@shared/types'
import { useYear } from '@shared/context'
import { usePermission } from '@shared/hooks'
import { eventBus, EVENTS, translateApiError } from '@shared/utils'
import CustomerForm from '../CustomerForm/CustomerForm'
import EntityList from '@components/EntityList/EntityList'
import { PersonExportAction } from '@components/PersonExportAction'
import { getCustomerColumns } from './columns'
import { describeCustomerDelete } from './utils/describeCustomerDelete'
import { PendingContactChangeActions, renderCustomerMobileCard } from './components'

export default function CustomerList() {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()
  const { message } = App.useApp()
  const [reloadCount, setReloadCount] = useState(0)
  // AT-353: read-only customers users see the list without any write action.
  const canWrite = usePermission('customers', 'write')

  const handleAddWinningNumber = async (customer: Customer, number: number) => {
    try {
      await customerService.addWinningNumber(customer.id, { number, year: currentYear })
      message.success(t('customers.winning_number_add_success', { number }))
      setReloadCount((prev) => prev + 1)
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
      setReloadCount((prev) => prev + 1)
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
      setReloadCount((prev) => prev + 1)
    } catch {
      message.error(t('customers.contact_change_accept_error'))
    }
  }

  const handleRejectContactChange = async (customer: Customer) => {
    try {
      await customerService.rejectContactChange(customer.id)
      message.success(t('customers.contact_change_reject_success'))
      setReloadCount((prev) => prev + 1)
    } catch {
      message.error(t('customers.contact_change_reject_error'))
    }
  }

  const columns = getCustomerColumns({
    t,
    onAddWinningNumber: canWrite ? handleAddWinningNumber : undefined,
    onRemoveWinningNumber: canWrite ? handleRemoveWinningNumber : undefined,
  })

  const renderMobileCard = (record: Customer) =>
    renderCustomerMobileCard(
      record,
      canWrite
        ? {
            t,
            onAddWinningNumber: handleAddWinningNumber,
            onRemoveWinningNumber: handleRemoveWinningNumber,
          }
        : { t }
    )

  return (
    <EntityList<Customer>
      // Reload, not remount: a new key would drop the search, which is not kept in the address.
      refreshKey={reloadCount}
      title={t('customers.title')}
      entityNameSingular={t('customers.entity_name_singular')}
      entityNamePlural={t('customers.entity_name_plural')}
      description={(year) => t('customers.description', { year })}
      service={{
        getAll: customerService.getAllCustomers,
        delete: customerService.deleteCustomer,
      }}
      entitiesKey="customers"
      describeDelete={(record) => describeCustomerDelete(record, t)}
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
