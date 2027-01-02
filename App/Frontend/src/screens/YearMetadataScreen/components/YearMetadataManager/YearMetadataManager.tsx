/**
 * YearMetadataManager Component
 * Manages year-specific tombola configuration (metadata)
 */

import { useState, useEffect, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { Card, Form, Typography, Alert, Button, Spin, App, Space } from 'antd'
import { TrophyOutlined } from '@ant-design/icons'
import { yearMetadataService } from '@shared/services/yearMetadata'
import { useYear } from '@shared/context'
import { usePermission } from '@shared/hooks'
import { isApiError, translateApiError, formatDateGerman, eventBus, EVENTS } from '@shared/utils'
import { HelpTooltip } from '@components/HelpTooltip'
import * as styles from './YearMetadataManager.styles'
import { YearMetadataForm } from './YearMetadataForm'
import { YearMetadataStats } from './YearMetadataStats'
import type { YearMetadata, YearMetadataFormData } from '@shared/types'

const { Text } = Typography

/**
 * YearMetadataManager Component - Manages year-specific tombola configuration.
 * @returns Year metadata form and manager component.
 */
export function YearMetadataManager() {
  const { t } = useTranslation('shared')
  const [form] = Form.useForm()
  const { message } = App.useApp()
  const { currentYear } = useYear()
  // AT-353: read-only draws users see the stats but not the edit form.
  const canWrite = usePermission('draws', 'write')

  const [metadata, setMetadata] = useState<YearMetadata | null>(null)
  const [loading, setLoading] = useState(false)
  const [exists, setExists] = useState(false)
  // Translated reason; empty if there is no specific one. Null without a load error.
  const [loadError, setLoadError] = useState<string | null>(null)

  const loadMetadata = useCallback(
    async function () {
      if (!currentYear) return

      setLoading(true)
      setLoadError(null)
      try {
        const data = await yearMetadataService.getMetadata(currentYear)
        if (data) {
          setMetadata(data)
          setExists(true)
          form.setFieldsValue({
            highest_ticket_number: data.highest_ticket_number,
            max_double_winners: data.max_double_winners,
            max_triple_winners: data.max_triple_winners,
          })
        } else {
          setMetadata(null)
          setExists(false)
          form.resetFields()
        }
      } catch (error: unknown) {
        setLoadError(translateApiError(error, ''))
        setMetadata(null)
        setExists(false)
        form.resetFields()
      } finally {
        setLoading(false)
      }
    },
    [currentYear, form]
  )

  useEffect(
    function () {
      loadMetadata()
    },
    [loadMetadata]
  )

  const handleRetry = async function () {
    await loadMetadata()
    // The draw section loads the settings on its own and may have failed as well.
    eventBus.emit(EVENTS.YEAR_METADATA_UPDATED)
  }

  const handleSubmit = async function (values: YearMetadataFormData) {
    if (!currentYear) {
      message.error(t('year_metadata.no_year_selected'))
      return
    }

    try {
      let result: YearMetadata
      if (exists) {
        result = await yearMetadataService.updateMetadata(currentYear, values)
        message.success(t('year_metadata.success_update'))
      } else {
        result = await yearMetadataService.createMetadata(currentYear, values)
        message.success(t('year_metadata.success_create'))
        setExists(true)
      }
      setMetadata(result)
      eventBus.emit(EVENTS.YEAR_METADATA_UPDATED)
    } catch (error: unknown) {
      const errorMsg = translateApiError(error, t('year_metadata.unknown_error'))
      if (isApiError(error) && error.errorCode === 'year_metadata.highest_below_existing') {
        form.setFields([{ name: 'highest_ticket_number', errors: [errorMsg] }])
        return
      }
      message.error(t('year_metadata.error_save') + errorMsg)
    }
  }

  const [lockedSubmit, saving] = useSubmitLock(handleSubmit)

  if (!currentYear) {
    return (
      <Alert
        title={t('year_metadata.no_year_selected')}
        description={t('year_metadata.select_year_desc')}
        type="warning"
        showIcon
      />
    )
  }

  return (
    <div style={styles.container}>
      <Card
        title={
          <Space>
            <TrophyOutlined />
            <span>
              {t('year_metadata.title')} {currentYear}
            </span>
            <HelpTooltip helpKey="help.yearMetadata.info" />
          </Space>
        }
        extra={
          exists &&
          metadata && (
            <Text type="secondary" style={styles.secondaryText}>
              {t('year_metadata.last_updated')} {formatDateGerman(new Date(metadata.updated_at))}
            </Text>
          )
        }
      >
        {loading ? (
          <div style={styles.emptyState}>
            <Spin size="large" />
            <div style={styles.emptyStateMessage}>
              <Text type="secondary">{t('year_metadata.loading_msg')}</Text>
            </div>
          </div>
        ) : loadError !== null ? (
          <Alert
            type="error"
            showIcon
            title={t('year_metadata.load_error')}
            description={loadError || t('year_metadata.load_error_desc')}
            action={<Button onClick={handleRetry}>{t('year_metadata.retry')}</Button>}
          />
        ) : (
          <>
            {metadata && exists && <YearMetadataStats metadata={metadata} t={t} />}
            {canWrite && (
              <YearMetadataForm
                form={form}
                saving={saving}
                exists={exists}
                onSubmit={lockedSubmit}
                t={t}
              />
            )}
          </>
        )}
      </Card>
    </div>
  )
}
