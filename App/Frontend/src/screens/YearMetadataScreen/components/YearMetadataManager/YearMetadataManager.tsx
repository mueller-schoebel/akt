/**
 * YearMetadataManager Component
 * Manages year-specific tombola configuration (metadata)
 */

import { useState, useEffect, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { Card, Form, Typography, Alert, Spin, App, Space } from 'antd'
import { TrophyOutlined } from '@ant-design/icons'
import { yearMetadataService } from '@shared/services/yearMetadata'
import { useYear } from '@shared/context'
import { usePermission } from '@shared/hooks'
import { translateApiError, formatDateGerman, eventBus, EVENTS } from '@shared/utils'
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
  const [saving, setSaving] = useState(false)
  const [exists, setExists] = useState(false)

  const loadMetadata = useCallback(
    async function () {
      if (!currentYear) return

      setLoading(true)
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
      } catch {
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

  const handleReset = async function () {
    if (!currentYear) {
      message.error(t('year_metadata.no_year_selected'))
      return
    }

    const resetValues = {
      highest_ticket_number: 0,
      max_double_winners: 0,
      max_triple_winners: 0,
    }

    form.setFieldsValue(resetValues)
    setSaving(true)
    try {
      const result = await yearMetadataService.updateMetadata(currentYear, resetValues)
      setMetadata(result)
      eventBus.emit(EVENTS.YEAR_METADATA_UPDATED)
      message.success(t('year_metadata.success_reset'))
    } catch (error: unknown) {
      const errorMsg = translateApiError(error, t('year_metadata.unknown_error'))
      message.error(t('year_metadata.error_reset') + errorMsg)
    } finally {
      setSaving(false)
    }
  }

  const handleSubmit = async function (values: YearMetadataFormData) {
    if (!currentYear) {
      message.error(t('year_metadata.no_year_selected'))
      return
    }

    setSaving(true)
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
      message.error(t('year_metadata.error_save') + errorMsg)
    } finally {
      setSaving(false)
    }
  }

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
        ) : (
          <>
            {metadata && exists && <YearMetadataStats metadata={metadata} t={t} />}
            {canWrite && (
              <YearMetadataForm
                form={form}
                saving={saving}
                exists={exists}
                onSubmit={handleSubmit}
                onReset={handleReset}
                t={t}
              />
            )}
          </>
        )}
      </Card>
    </div>
  )
}
