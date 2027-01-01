/* eslint-disable jsdoc/require-jsdoc */
/**
 * TicketList Component
 * Lists a year's tickets — blank and assigned — with QR code preview and downloads.
 */

import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { App, Button, Space, Tag, Typography } from 'antd'
import { DownloadOutlined, QrcodeOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/lib/table'
import { HelpTooltip } from '@components/HelpTooltip'
import EntityList from '@components/EntityList/EntityList'
import ticketService from '@shared/services/customer/ticketService'
import { useYear } from '@shared/context'
import { useUrlState } from '@shared/hooks'
import { oneOf } from '@shared/utils/urlState'
import { CustomerOriginTag } from '@shared/components/CustomerOriginTag'
import { LateClaimTag } from '@shared/components/LateClaimTag'
import type { WinningNumberListItem, WinningNumberStatus } from '@shared/types'
import { translateApiError } from '@shared/utils'
import {
  BulkGenerateModal,
  TicketListToolbar,
  TicketQrModal,
  renderTicketMobileCard,
} from './components'

const { Text } = Typography

/**
 * TicketList Component
 *
 * Unlike the customer list, this shows blank tickets too — the ones the
 * print shop needs QR codes for before any customer exists. Deleting is
 * deliberately not offered: a ticket's QR code may already be printed, and
 * deleting it would permanently break that physical code.
 * @returns The ticket list with its toolbar and modals.
 */
export function TicketList() {
  const { t, i18n } = useTranslation('shared')
  const { message } = App.useApp()
  const { currentYear } = useYear()
  const [status, setStatus] = useUrlState<WinningNumberStatus>(
    'winning_numbers.status',
    'all',
    oneOf<WinningNumberStatus>('assigned', 'unassigned')
  )
  const [reloadCount, setReloadCount] = useState(0)
  const [qrTicket, setQrTicket] = useState<WinningNumberListItem | null>(null)
  const [bulkOpen, setBulkOpen] = useState(false)

  const service = useMemo(
    () => ({
      getAll: (
        page: number,
        perPage: number,
        search?: string,
        year?: number,
        sortBy?: string,
        sortOrder?: 'asc' | 'desc'
      ) => ticketService.getAll(page, perPage, search, year, sortBy, sortOrder, status),
      // Never called — hideDeleteAction is set — but EntityListService requires it.
      delete: async () => {},
    }),
    [status]
  )

  const handleDownloadPng = async (ticket: WinningNumberListItem) => {
    try {
      await ticketService.downloadQrCode(ticket, 'png')
    } catch (error: unknown) {
      message.error(translateApiError(error, t('tickets.download_error')))
    }
  }

  const columns: ColumnsType<WinningNumberListItem> = [
    {
      title: t('tickets.columns.number'),
      dataIndex: 'number',
      key: 'number',
      width: 130,
      sorter: true,
      render: (number: number) => <Text strong>{number}</Text>,
    },
    {
      title: (
        <>
          {t('tickets.columns.status')} <HelpTooltip helpKey="help.tickets.status" />
        </>
      ),
      key: 'status',
      width: 240,
      render: (_, record) =>
        record.customer_name ? (
          <Space size={4} wrap>
            <Tag color="green">{t('tickets.status.assigned')}</Tag>
            <Text>{record.customer_name}</Text>
            <CustomerOriginTag origin={record.customer_data_origin} />
            <LateClaimTag claimedAt={record.late_claimed_at} />
          </Space>
        ) : (
          <Tag>{t('tickets.status.unassigned')}</Tag>
        ),
    },
    {
      title: (
        <>
          {t('tickets.columns.claim_url')} <HelpTooltip helpKey="help.tickets.claimUrl" />
        </>
      ),
      dataIndex: 'claim_url',
      key: 'claim_url',
      ellipsis: true,
      render: (url: string) => (
        <Text copyable={{ text: url }} type="secondary" ellipsis={{ tooltip: url }}>
          {url}
        </Text>
      ),
    },
    {
      title: t('tickets.columns.created_at'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 140,
      sorter: true,
      render: (createdAt: string) => new Date(createdAt).toLocaleDateString(i18n.language),
    },
  ]

  return (
    <>
      <EntityList<WinningNumberListItem>
        title={t('tickets.title')}
        entityNameSingular={t('tickets.entity_name_singular')}
        entityNamePlural={t('tickets.entity_name_plural')}
        description={(year) => t('tickets.description', { year })}
        icon={<QrcodeOutlined />}
        service={service}
        entitiesKey="winning_numbers"
        columns={columns}
        searchPlaceholder={t('tickets.search_placeholder')}
        useYearFilter={true}
        currentYear={currentYear}
        renderMobileCard={(record) => renderTicketMobileCard(record, t, i18n.language)}
        hideCreateButton
        hideEditAction
        hideDeleteAction
        refreshKey={`${status}:${reloadCount}`}
        customFilters={
          <TicketListToolbar
            year={currentYear}
            status={status}
            onStatusChange={setStatus}
            onBulkGenerateClick={() => setBulkOpen(true)}
          />
        }
        additionalActions={(record) => (
          <Space size="small">
            <HelpTooltip helpKey="help.tickets.showQr">
              <Button
                type="text"
                icon={<QrcodeOutlined />}
                aria-label={t('tickets.actions.show_qr')}
                onClick={() => setQrTicket(record)}
              />
            </HelpTooltip>
            <HelpTooltip helpKey="help.tickets.downloadPng">
              <Button
                type="text"
                icon={<DownloadOutlined />}
                aria-label={t('tickets.actions.download_png')}
                onClick={() => handleDownloadPng(record)}
              />
            </HelpTooltip>
          </Space>
        )}
      />

      <TicketQrModal ticket={qrTicket} onClose={() => setQrTicket(null)} />
      <BulkGenerateModal
        open={bulkOpen}
        year={currentYear}
        onClose={() => setBulkOpen(false)}
        onGenerated={() => {
          setBulkOpen(false)
          setReloadCount((count) => count + 1)
        }}
      />
    </>
  )
}

export default TicketList
