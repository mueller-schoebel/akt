import { useState } from 'react'
import { Card, Select, Button, App, Space, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { useAuth } from '@shared/hooks'
import { organizationSettingsService } from '@shared/services/organizationSettings'
import { formatCurrency, translateApiError } from '@shared/utils'
import { RetentionSettingsCard } from './components/RetentionSettingsCard'

const CURRENCY_OPTIONS = Intl.supportedValuesOf('currency').map((code) => ({
  value: code,
  label: code,
}))

/**
 * Org-admin self-service settings screen (AT-200) — currently holds only
 * the organization's currency, with room for more org-level settings later.
 * @returns React element.
 */
export function OrganizationSettingsScreen() {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const { user, refreshProfile } = useAuth()
  const [currency, setCurrency] = useState(user?.currency ?? 'EUR')
  const [saving, setSaving] = useState(false)

  /**
   * Persists the selected currency to the backend, then refreshes the
   * cached profile so the new currency is reflected across the app
   * without a re-login.
   * @returns Promise that resolves once the save attempt completes.
   */
  const handleSave = async () => {
    setSaving(true)
    try {
      await organizationSettingsService.updateCurrency(currency)
      await refreshProfile()
      message.success(t('settings.currency.save_success'))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('settings.currency.save_error')))
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <Card title={t('settings.title')}>
        <Space orientation="vertical" size={4} style={{ width: '100%' }}>
          <Typography.Text strong>{t('settings.currency.label')}</Typography.Text>
          <Typography.Text type="secondary">{t('settings.currency.description')}</Typography.Text>
          <Space wrap style={{ marginTop: 8 }}>
            <Select
              value={currency}
              onChange={setCurrency}
              options={CURRENCY_OPTIONS}
              showSearch
              style={{ width: 200 }}
              aria-label={t('settings.currency.label')}
            />
            <Button type="primary" onClick={handleSave} loading={saving}>
              {t('settings.currency.save_button')}
            </Button>
            <Typography.Text type="secondary">
              {t('settings.currency.preview')}: {formatCurrency(1234.5, currency)}
            </Typography.Text>
          </Space>
        </Space>
      </Card>
      <RetentionSettingsCard />
    </>
  )
}

export default OrganizationSettingsScreen
