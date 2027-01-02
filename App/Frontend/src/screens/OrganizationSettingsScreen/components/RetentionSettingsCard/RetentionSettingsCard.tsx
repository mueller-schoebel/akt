import { useEffect, useState } from 'react'
import { Alert, App, Button, Card, Space, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { RetentionEffect } from '@shared/components/RetentionEffect'
import { organizationSettingsService } from '@shared/services/organizationSettings'
import type { OrganizationRetention, OrganizationRetentionUpdate } from '@shared/types/organization'
import { translateApiError } from '@shared/utils'
import { RetentionField } from './components/RetentionField'

/**
 * Org-admin card for the retention of customer and donor personal data (AT-208).
 *
 * Loads the saved settings, lets the admin choose per group between the
 * platform default, a custom number of months after season end, or never,
 * and shows a read-only preview of how many people the saved values would
 * anonymize right now. Before a shorter period is saved, the card shows its
 * effect and asks for confirmation. Nothing is anonymized by saving; a daily backend job
 * applies the saved periods, once the operator has switched it on.
 * @returns React element.
 */
export function RetentionSettingsCard() {
  const { t } = useTranslation('shared')
  const { message, modal } = App.useApp()
  const [settings, setSettings] = useState<OrganizationRetention | null>(null)
  const [customer, setCustomer] = useState<number | null>(null)
  const [donor, setDonor] = useState<number | null>(null)
  const [saving, setSaving] = useState(false)

  /**
   * Applies loaded or saved settings to both the view and the form state.
   * @param loaded - Settings returned by the backend.
   */
  const apply = (loaded: OrganizationRetention) => {
    setSettings(loaded)
    setCustomer(loaded.customer_retention_months)
    setDonor(loaded.donor_retention_months)
  }

  useEffect(() => {
    let cancelled = false
    organizationSettingsService
      .getRetention()
      .then((loaded) => {
        if (!cancelled) apply(loaded)
      })
      .catch((error: unknown) => {
        if (!cancelled) message.error(translateApiError(error, t('settings.retention.load_error')))
      })
    return () => {
      cancelled = true
    }
    // Load once on mount; t/message identity churn must not refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  /**
   * Checks the effect of the chosen periods and asks for confirmation if one gets shorter.
   * @param values - The periods to check.
   * @returns True if the periods may be saved.
   */
  const confirmEffect = async (values: OrganizationRetentionUpdate): Promise<boolean> => {
    let preview
    try {
      preview = await organizationSettingsService.previewRetention(values)
    } catch (error: unknown) {
      message.error(translateApiError(error, t('settings.retention.preview_error')))
      return false
    }
    if (!preview.shortened) return true
    return modal.confirm({
      title: t('settings.retention.confirm_title'),
      content: (
        <RetentionEffect preview={preview}>
          {t('settings.retention.confirm_body', {
            customers: preview.affected_customers,
            donors: preview.affected_donors,
            spared: preview.spared_customers_open_prize,
          })}
        </RetentionEffect>
      ),
      okText: t('settings.retention.confirm_ok'),
      okButtonProps: { danger: true },
      cancelText: t('common.cancel'),
    })
  }

  /**
   * Persists the chosen periods and refreshes the preview.
   * @returns Promise that resolves once the save attempt completes.
   */
  const handleSave = async () => {
    const values = { customer_retention_months: customer, donor_retention_months: donor }
    setSaving(true)
    try {
      if (!(await confirmEffect(values))) return
      apply(await organizationSettingsService.updateRetention(values))
      message.success(t('settings.retention.save_success'))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('settings.retention.save_error')))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card title={t('settings.retention.title')} style={{ marginTop: 16 }}>
      <Space orientation="vertical" size={16} style={{ width: '100%' }}>
        <Typography.Text type="secondary">{t('settings.retention.description')}</Typography.Text>
        {settings && (
          <>
            <RetentionField
              label={t('settings.retention.customers_label')}
              value={customer}
              defaultMonths={settings.default_customer_months}
              min={settings.min_months}
              max={settings.max_months}
              disabled={saving}
              onChange={setCustomer}
            />
            <RetentionField
              label={t('settings.retention.donors_label')}
              value={donor}
              defaultMonths={settings.default_donor_months}
              min={settings.min_months}
              max={settings.max_months}
              disabled={saving}
              onChange={setDonor}
            />
            <Alert
              type="info"
              showIcon
              title={t('settings.retention.preview', {
                customers: settings.affected_customers,
                donors: settings.affected_donors,
              })}
              description={t('settings.retention.preview_note', {
                spared: settings.spared_customers_open_prize,
              })}
            />
            <Button type="primary" onClick={handleSave} loading={saving}>
              {t('settings.retention.save_button')}
            </Button>
          </>
        )}
      </Space>
    </Card>
  )
}

export default RetentionSettingsCard
