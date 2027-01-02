/**
 * DonatorLogoControl Component
 * Avatar preview plus upload/remove controls for a donator's logo.
 * Upload is disabled when the backend reports the virus scanner as unavailable.
 */

import { useState } from 'react'
import { Avatar, Button, Space, Tooltip, Upload, App } from 'antd'
import { DeleteOutlined, ShopOutlined, UploadOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { HelpTooltip } from '@components/HelpTooltip'
import { donatorService } from '@shared/services/donator'
import { translateApiError } from '@shared/utils'
import { useDonatorLogo, useSystemCapabilities } from '@shared/hooks'
import type { Donator } from '@shared/types/donator'
import { FocusedPopconfirm } from '@components/FocusedPopconfirm'

interface DonatorLogoControlProps {
  donator: Donator
  onLogoChanged?: () => void
}

/**
 * DonatorLogoControl - Avatar preview plus upload/remove controls for a donator's logo.
 * @param root0 - Component props
 * @param root0.donator - The donator being edited (must already exist, i.e. have an id).
 * @param root0.onLogoChanged - Optional callback after a successful upload or delete (e.g. to refresh a list in the background); must not close the surrounding form.
 * @returns Logo preview and upload/remove control group.
 */
export function DonatorLogoControl({ donator, onLogoChanged }: DonatorLogoControlProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [hasLogo, setHasLogo] = useState(donator.has_logo)
  const [refreshKey, setRefreshKey] = useState(0)
  const { logoUrl } = useDonatorLogo(donator.id, hasLogo, refreshKey)
  const { logoUploadAvailable } = useSystemCapabilities()

  /**
   * Uploads a new logo for the donator.
   * @param file - The selected file.
   * @returns `false` to keep antd's Upload from attempting its own request.
   */
  const handleUpload = (file: File): boolean => {
    donatorService
      .uploadDonatorLogo(donator.id, file)
      .then(() => {
        message.success(t('donators.form.logo_upload_success'))
        setHasLogo(true)
        setRefreshKey((key) => key + 1)
        onLogoChanged?.()
      })
      .catch((error: unknown) => {
        message.error(translateApiError(error, t('donators.form.logo_upload_error')))
      })
    return false
  }

  /** Deletes the donator's current logo. */
  const handleDelete = () => {
    donatorService
      .deleteDonatorLogo(donator.id)
      .then(() => {
        message.success(t('donators.form.logo_delete_success'))
        setHasLogo(false)
        setRefreshKey((key) => key + 1)
        onLogoChanged?.()
      })
      .catch((error: unknown) => {
        message.error(translateApiError(error, t('donators.form.logo_delete_error')))
      })
  }

  return (
    <Space align="center">
      <Avatar shape="square" size={64} src={logoUrl} icon={<ShopOutlined />} />
      <Tooltip title={logoUploadAvailable ? undefined : t('clamav_status.logo_upload_disabled')}>
        <span>
          <Upload
            accept=".png,.jpg,.jpeg,.svg"
            showUploadList={false}
            beforeUpload={handleUpload}
            disabled={!logoUploadAvailable}
            data-testid="donator-logo-input"
          >
            <Button icon={<UploadOutlined />} disabled={!logoUploadAvailable}>
              {t('donators.form.logo_upload_hint')}
            </Button>
          </Upload>
        </span>
      </Tooltip>
      {hasLogo && (
        // HelpTooltip outside: it does not pass the click handler of Popconfirm to its child.
        <HelpTooltip helpKey="help.donators.logoDelete">
          <FocusedPopconfirm
            title={t('donators.form.logo_delete_confirm_title')}
            onConfirm={handleDelete}
          >
            <Button
              icon={<DeleteOutlined />}
              danger
              type="text"
              aria-label={t('help.donators.logoDelete')}
            />
          </FocusedPopconfirm>
        </HelpTooltip>
      )}
    </Space>
  )
}
