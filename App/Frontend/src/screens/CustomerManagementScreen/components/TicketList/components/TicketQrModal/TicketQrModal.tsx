/**
 * TicketQrModal Component
 * Previews one ticket's QR code and offers it as PNG or SVG download.
 */

import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, App, Button, Modal, Space, Spin, Typography } from 'antd'
import { DownloadOutlined } from '@ant-design/icons'
import ticketService from '@shared/services/customer/ticketService'
import type { QrCodeFormat, WinningNumberListItem } from '@shared/types'
import { translateApiError } from '@shared/utils'

const { Text } = Typography

/**
 * Props for TicketQrModal component.
 */
export interface TicketQrModalProps {
  /** The ticket to show, or `null` to keep the modal closed. */
  ticket: WinningNumberListItem | null
  onClose: () => void
}

/**
 * TicketQrModal Component
 *
 * The preview image comes from the backend — the same renderer the
 * print-shop export uses — so what an admin sees here is exactly what gets
 * printed. It's fetched as an authenticated Blob (a plain `<img src>` can't
 * send the JWT) and its object URL is revoked when the ticket changes or
 * the modal closes.
 * @param props - Component props.
 * @param props.ticket - The ticket to show, or `null` when closed.
 * @param props.onClose - Called when the modal should close.
 * @returns The QR code modal.
 */
export function TicketQrModal({ ticket, onClose }: TicketQrModalProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [imageUrl, setImageUrl] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [downloading, setDownloading] = useState<QrCodeFormat | null>(null)

  useEffect(() => {
    if (!ticket) return
    let cancelled = false
    let objectUrl: string | null = null
    setImageUrl(null)
    setLoadError(null)

    ticketService
      .getQrCodeBlob(ticket.id, 'png')
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setImageUrl(objectUrl)
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(translateApiError(error, t('tickets.qr_modal.load_error')))
      })

    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [ticket, t])

  /**
   * Downloads the current ticket's QR code, reporting failures as a translated message.
   * @param format - `png` or `svg`.
   */
  const handleDownload = async (format: QrCodeFormat) => {
    if (!ticket) return
    setDownloading(format)
    try {
      await ticketService.downloadQrCode(ticket, format)
    } catch (error: unknown) {
      message.error(translateApiError(error, t('tickets.download_error')))
    } finally {
      setDownloading(null)
    }
  }

  return (
    <Modal
      open={ticket !== null}
      title={ticket ? t('tickets.qr_modal.title', { number: ticket.number, year: ticket.year }) : ''}
      onCancel={onClose}
      destroyOnHidden
      footer={
        <Space>
          <Button
            icon={<DownloadOutlined />}
            loading={downloading === 'svg'}
            disabled={!imageUrl}
            onClick={() => handleDownload('svg')}
          >
            {t('tickets.qr_modal.download_svg')}
          </Button>
          <Button
            type="primary"
            icon={<DownloadOutlined />}
            loading={downloading === 'png'}
            disabled={!imageUrl}
            onClick={() => handleDownload('png')}
          >
            {t('tickets.qr_modal.download_png')}
          </Button>
        </Space>
      }
    >
      {ticket && (
        <Space orientation="vertical" size="middle" style={{ width: '100%', alignItems: 'center' }}>
          {loadError && <Alert type="error" showIcon title={loadError} />}
          {!loadError && !imageUrl && <Spin />}
          {imageUrl && (
            <img
              src={imageUrl}
              alt={t('tickets.qr_modal.image_alt', { number: ticket.number })}
              style={{ width: 260, height: 260, imageRendering: 'pixelated' }}
            />
          )}
          <Text copyable type="secondary" style={{ wordBreak: 'break-all' }}>
            {ticket.claim_url}
          </Text>
        </Space>
      )}
    </Modal>
  )
}

export default TicketQrModal
