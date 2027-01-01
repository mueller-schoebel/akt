import { useEffect, useRef, useState } from 'react'
import { App, InputNumber, Space, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { retentionDefaultsService } from '@shared/services/organization/retentionDefaultsService'
import type { RetentionDefaults } from '@shared/types/organization'
import { translateApiError } from '@shared/utils'

const { Text } = Typography
const MAX_MONTHS = 120

/**
 * Super-Admin row for the platform default retention of customer and donor
 * data in months after season end (AT-208). `0` means never. Saves on blur
 * of either input; a shorter period first shows its effect and asks for
 * confirmation. Organizations without their own override use these values.
 * @returns React element.
 */
export function RetentionDefaultsSetting() {
  const { t } = useTranslation('shared')
  const { message, modal } = App.useApp()
  const [values, setValues] = useState<RetentionDefaults | null>(null)
  const [saving, setSaving] = useState(false)
  // Last value the backend confirmed; inputs edit `values` optimistically.
  const saved = useRef<RetentionDefaults | null>(null)
  // Blocks a second save while a preview, dialog or request is open (blur can fire twice).
  const busy = useRef(false)

  useEffect(() => {
    let cancelled = false
    retentionDefaultsService
      .getRetentionDefaults()
      .then((loaded) => {
        if (!cancelled) {
          saved.current = loaded
          setValues(loaded)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled)
          message.error(translateApiError(error, t('organizations.retention_defaults.load_error')))
      })
    return () => {
      cancelled = true
    }
    // Load once on mount; t/message identity churn must not refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  /**
   * Checks the effect of new values and asks for confirmation if a period gets shorter.
   * @param next - The values to check.
   * @returns True if the values may be saved.
   */
  const confirmEffect = async (next: RetentionDefaults): Promise<boolean> => {
    let preview
    try {
      preview = await retentionDefaultsService.previewRetentionDefaults(next)
    } catch (error: unknown) {
      message.error(translateApiError(error, t('organizations.retention_defaults.preview_error')))
      return false
    }
    if (!preview.shortened) return true
    return modal.confirm({
      title: t('organizations.retention_defaults.confirm_title'),
      content: (
        <>
          <p>
            {t('organizations.retention_defaults.confirm_body', {
              customers: preview.affected_customers,
              donors: preview.affected_donors,
              organizations: preview.affected_organizations,
              spared: preview.spared_customers_open_prize,
            })}
          </p>
          {preview.unchecked_organizations > 0 && (
            <p>
              {t('organizations.retention_defaults.confirm_unchecked', {
                organizations: preview.unchecked_organizations,
              })}
            </p>
          )}
          <p>{t('organizations.retention_defaults.confirm_note')}</p>
        </>
      ),
      okText: t('organizations.retention_defaults.confirm_ok'),
      okButtonProps: { danger: true },
      cancelText: t('common.cancel'),
    })
  }

  /**
   * Saves changed values, restoring the previous ones on cancel or failure.
   * @param next - The values to persist.
   * @returns Promise that resolves once the save attempt completes.
   */
  const save = async (next: RetentionDefaults) => {
    const unchanged =
      next.customer_retention_months === saved.current?.customer_retention_months &&
      next.donor_retention_months === saved.current?.donor_retention_months
    if (unchanged || busy.current) return
    busy.current = true
    setSaving(true)
    try {
      if (!(await confirmEffect(next))) {
        setValues(saved.current)
        return
      }
      const confirmed = await retentionDefaultsService.setRetentionDefaults(next)
      saved.current = confirmed
      setValues(confirmed)
      message.success(t('organizations.retention_defaults.save_success'))
    } catch (error: unknown) {
      setValues(saved.current)
      message.error(translateApiError(error, t('organizations.retention_defaults.save_error')))
    } finally {
      busy.current = false
      setSaving(false)
    }
  }

  /**
   * Builds an input for one group that saves on blur.
   * @param key - Which default the input edits.
   * @param label - Accessible label.
   * @returns The input element.
   */
  const input = (key: keyof RetentionDefaults, label: string) => (
    <InputNumber
      min={0}
      max={MAX_MONTHS}
      precision={0}
      value={values?.[key] ?? null}
      disabled={saving || values === null}
      addonBefore={label}
      onChange={(value) => values && value !== null && setValues({ ...values, [key]: value })}
      onPressEnter={(e) => (e.target as HTMLInputElement).blur()}
      onBlur={() => values && void save(values)}
      aria-label={label}
    />
  )

  return (
    <div
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        gap: 16,
        flexWrap: 'wrap',
        padding: '8px 0',
      }}
    >
      <div>
        <Text strong style={{ display: 'block' }}>
          {t('organizations.retention_defaults.label')}
        </Text>
        <Text type="secondary">
          {t('organizations.platform_settings.retention_defaults_description')}
        </Text>
      </div>
      <Space wrap>
        {input('customer_retention_months', t('organizations.retention_defaults.customers'))}
        {input('donor_retention_months', t('organizations.retention_defaults.donors'))}
      </Space>
    </div>
  )
}

export default RetentionDefaultsSetting
