/**
 * TicketListToolbar Component
 * Status filter and year-wide actions (generate, Excel export, QR ZIP) above the ticket list.
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { App, Button, Segmented, Space } from 'antd'
import { FileExcelOutlined, FileZipOutlined, PlusOutlined } from '@ant-design/icons'
import { PermissionGuard } from '@shared/components/PermissionGuard'
import { downloadPrintShopExport, downloadPrintShopQrZip } from '@shared/services/export'
import type { WinningNumberStatus } from '@shared/types'
import { translateApiError } from '@shared/utils'

/**
 * Props for TicketListToolbar component.
 */
export interface TicketListToolbarProps {
  year: number
  status: WinningNumberStatus
  onStatusChange: (status: WinningNumberStatus) => void
  onBulkGenerateClick: () => void
}

/**
 * TicketListToolbar Component
 *
 * The Excel and ZIP downloads need `reports` (they're export endpoints)
 * plus `customers:write`, because both hand out every ticket's claim
 * secret; generating tickets needs `customers:write` as well.
 * @param props - Component props.
 * @param props.year - The year the downloads are for.
 * @param props.status - The active status filter.
 * @param props.onStatusChange - Called when the status filter changes.
 * @param props.onBulkGenerateClick - Called to open the bulk-generate modal.
 * @returns The toolbar.
 */
export function TicketListToolbar({
  year,
  status,
  onStatusChange,
  onBulkGenerateClick,
}: TicketListToolbarProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [downloading, setDownloading] = useState<'excel' | 'zip' | null>(null)

  /**
   * Runs a year-wide download, reporting failures as a translated message.
   * @param kind - Which button is busy.
   * @param download - The export service call for the year.
   */
  const runDownload = async (kind: 'excel' | 'zip', download: (year: number) => Promise<void>) => {
    setDownloading(kind)
    try {
      await download(year)
    } catch (error: unknown) {
      message.error(translateApiError(error, t('tickets.download_error')))
    } finally {
      setDownloading(null)
    }
  }

  return (
    <Space wrap style={{ width: '100%', justifyContent: 'space-between' }}>
      <Segmented<WinningNumberStatus>
        value={status}
        onChange={onStatusChange}
        options={[
          { value: 'all', label: t('tickets.status.all') },
          { value: 'unassigned', label: t('tickets.status.unassigned') },
          { value: 'assigned', label: t('tickets.status.assigned') },
        ]}
      />
      <Space wrap>
        <PermissionGuard feature="customers" level="write">
          <Button icon={<PlusOutlined />} onClick={onBulkGenerateClick}>
            {t('tickets.toolbar.bulk_generate')}
          </Button>
        </PermissionGuard>
        <PermissionGuard feature="reports">
          <PermissionGuard feature="customers" level="write">
            <Button
              icon={<FileExcelOutlined />}
              loading={downloading === 'excel'}
              onClick={() => runDownload('excel', downloadPrintShopExport)}
            >
              {t('tickets.toolbar.print_shop_export')}
            </Button>
            <Button
              icon={<FileZipOutlined />}
              loading={downloading === 'zip'}
              onClick={() => runDownload('zip', downloadPrintShopQrZip)}
            >
              {t('tickets.toolbar.qr_zip')}
            </Button>
          </PermissionGuard>
        </PermissionGuard>
      </Space>
    </Space>
  )
}

export default TicketListToolbar
