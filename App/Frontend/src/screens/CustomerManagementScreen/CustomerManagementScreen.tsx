import { Alert, Tabs } from 'antd'
import { useTranslation } from 'react-i18next'
import { useAuth, useIsMobile, usePermission, useUrlState } from '@shared/hooks'
import { oneOf } from '@shared/utils/urlState'
import { CustomerList, TicketList } from './components'

/**
 * CustomerManagementScreen - Main customer management interface
 * Tabs for the customer list and for all tickets of the year with their QR codes
 * @returns Customer management screen with tabs for customers and tickets
 */
export function CustomerManagementScreen() {
  const { t } = useTranslation('shared')
  const { isMobile } = useIsMobile()
  const { user } = useAuth()
  // Only an explicit `false` locks the tab: the backend rejects ticket/QR
  // requests for a PWA-disabled org on its own (AT-235).
  const pwaDisabled = user?.pwa_enabled === false
  // Ticket list and QR codes expose each ticket's claim secret, so the
  // backend serves them only with `customers:write`, not plain read.
  const canSeeTickets = usePermission('customers', 'write')

  let ticketsContent = <TicketList />
  if (pwaDisabled) {
    ticketsContent = <Alert type="info" showIcon message={t('tickets.pwa_disabled_note')} />
  } else if (!canSeeTickets) {
    ticketsContent = <Alert type="info" showIcon message={t('tickets.write_permission_note')} />
  }

  const [activeTab, setActiveTab] = useUrlState<string>(
    'customers.tab',
    'customers',
    oneOf('customers', 'tickets')
  )

  const tabItems = [
    {
      key: 'customers',
      label: t('customers.title'),
      children: <CustomerList />,
    },
    {
      key: 'tickets',
      label: t('tickets.tab_title'),
      children: ticketsContent,
    },
  ]

  return (
    <Tabs
      activeKey={activeTab}
      onChange={setActiveTab}
      items={tabItems}
      style={{ padding: isMobile ? 0 : '0 24px 24px 24px' }}
    />
  )
}
