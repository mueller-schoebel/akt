import { HelpTooltip } from '@components/HelpTooltip'
import React, { useState, useEffect } from 'react'
import { Button, Dropdown, Space, Typography } from 'antd'
import type { MenuProps } from 'antd'
import { DownOutlined, DownloadOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import {
  downloadDrawExports,
  getExportTypes,
  downloadIndividualExport,
} from '@shared/services/export'
import type { ExportType } from '@shared/services/export'
import { translateApiError } from '@shared/utils'
import { analyticsService } from '@shared/services/analytics'
import { styles } from './ExportButton.styles'

type Props = {
  year?: number
}

/**
 * ExportButton - Downloads draw exports for a specified year with dropdown selection
 * @param root0 - Component props
 * @param root0.year - Optional year to export
 * @returns Dropdown.Button component with split actions
 */
const ExportButton: React.FC<Props> = ({ year }) => {
  const { t, i18n } = useTranslation('shared')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [types, setTypes] = useState<ExportType[]>([])
  const [fetchingTypes, setFetchingTypes] = useState(false)

  // Fetch available export types when year or language changes
  useEffect(() => {
    if (!year) return
    let active = true

    /**
     * Fetches export types from backend API and updates state
     * @returns Promise that resolves when fetch completes
     */
    const fetchTypes = async () => {
      setFetchingTypes(true)
      try {
        const data = await getExportTypes(year, i18n.language)
        if (active) {
          setTypes(data)
        }
      } catch (e) {
        console.error('Failed to fetch export types:', e)
      } finally {
        if (active) {
          setFetchingTypes(false)
        }
      }
    }

    fetchTypes()

    return () => {
      active = false
    }
  }, [year, i18n.language])

  /**
   * Handles export button click event and downloads all as ZIP
   * @returns Promise that resolves when zip download completes
   */
  const handleDownloadZip = async () => {
    setLoading(true)
    setError(null)
    try {
      await downloadDrawExports(year)
      analyticsService.trackEvent('export_used', { export_type: 'zip' })
    } catch (e: unknown) {
      setError(translateApiError(e, t('draw.export_error')))
    } finally {
      setLoading(false)
    }
  }

  /**
   * Handles individual export download
   * @param typeId - The export type ID to download
   * @returns Promise that resolves when download completes
   */
  const handleDownloadIndividual = async (typeId: string) => {
    if (!year) return
    setLoading(true)
    setError(null)
    try {
      await downloadIndividualExport(year, typeId, i18n.language)
      analyticsService.trackEvent('export_used', { export_type: 'individual' })
    } catch (e: unknown) {
      setError(translateApiError(e, t('draw.export_error')))
    } finally {
      setLoading(false)
    }
  }

  /**
   * Handles click events on dropdown menu items
   * @param info - Menu click event info
   */
  const handleMenuClick: MenuProps['onClick'] = (info) => {
    if (info.key === 'zip') {
      handleDownloadZip()
    } else {
      handleDownloadIndividual(info.key)
    }
  }

  // Construct dropdown items
  const menuItems: MenuProps['items'] = fetchingTypes
    ? [{ key: 'loading', label: t('draw.export_loading'), disabled: true }]
    : [
        ...types.map((type) => ({
          key: type.id,
          label: type.name,
        })),
        { type: 'divider' as const },
        {
          key: 'zip',
          label: t('draw.export_zip'),
        },
      ]

  return (
    <div>
      <Space.Compact style={styles.button}>
        <Button
          onClick={handleDownloadZip}
          loading={loading}
          icon={<DownloadOutlined />}
          type="default"
          size="large"
        >
          {t('draw.export_download')}
        </Button>
        <HelpTooltip helpKey="help.export.moreFormats">
          <Dropdown
            menu={{ items: menuItems, onClick: handleMenuClick }}
            trigger={['click']}
            onOpenChange={(open) => open && analyticsService.trackEvent('export_menu_opened')}
            placement="bottomRight"
          >
            <Button
              type="default"
              size="large"
              icon={<DownOutlined />}
              loading={loading}
              aria-label={t('help.export.moreFormats')}
            />
          </Dropdown>
        </HelpTooltip>
      </Space.Compact>
      {error && (
        <Typography.Text type="danger" style={styles.button}>
          {error}
        </Typography.Text>
      )}
    </div>
  )
}

export default ExportButton
