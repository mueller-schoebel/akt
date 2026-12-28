import { useEffect, useState } from 'react'
import type { TFunction } from 'i18next'
import type { MessageInstance } from 'antd/es/message/interface'
import type { HookAPI } from 'antd/es/modal/useModal'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { translateApiError } from '@shared/utils'
import { OrgRetentionDeleteList } from '../../OrgRetentionDeleteList'

interface UseOrgRetentionDaysSettingProps {
  t: TFunction
  message: MessageInstance
  modal: HookAPI
  locale: string
}

interface UseOrgRetentionDaysSettingResult {
  days: number | null
  loading: boolean
  save: (days: number) => Promise<void>
}

/**
 * Loads and updates the Super-Admin-only "org soft-delete retention" setting (AT-216).
 *
 * Backs an `InputNumber` in `OrganizationList`'s header: loads the current
 * value on mount via `appSettingService.getOrgRetentionDays`, and on save
 * calls `appSettingService.setOrgRetentionDays`, reverting the displayed
 * value if the request fails.
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @param props.modal - Ant Design `modal` instance (from `App.useApp()`) for the delete confirmation.
 * @param props.locale - Locale for the dates in the delete confirmation.
 * @returns The current retention window in days (`null` until loaded), a loading flag, and a `save` handler.
 */
export function useOrgRetentionDaysSetting({
  t,
  message,
  modal,
  locale,
}: UseOrgRetentionDaysSettingProps): UseOrgRetentionDaysSettingResult {
  const [days, setDays] = useState<number | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let cancelled = false
    appSettingService
      .getOrgRetentionDays()
      .then((value) => {
        if (!cancelled) setDays(value)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          message.error(translateApiError(err, t('organizations.org_retention.load_error')))
        }
      })
    return () => {
      cancelled = true
    }
    // Intentionally run once on mount only — t/message identity churn should
    // not re-trigger the initial load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  /**
   * Persist a new org retention window, reverting the displayed value if the
   * request fails.
   * @param value - The new retention window, in days.
   * @param previous - The value to restore if saving fails.
   * @returns A promise that resolves once the update (or its rollback) completes.
   */
  const persist = async (value: number, previous: number | null) => {
    setDays(value)
    setLoading(true)
    try {
      const updated = await appSettingService.setOrgRetentionDays(value)
      setDays(updated)
      message.success(t('organizations.org_retention.save_success'))
    } catch (err: unknown) {
      setDays(previous)
      message.error(translateApiError(err, t('organizations.org_retention.save_error')))
    } finally {
      setLoading(false)
    }
  }

  /**
   * Save a new window. The cleanup job permanently drops every soft-deleted org older than
   * the window, so if the new value would expire organizations right now, list them and
   * require explicit confirmation first.
   * @param value - The new retention window, in days.
   * @returns A promise that resolves once the value is saved or the dialog is shown.
   */
  const save = async (value: number) => {
    const previous = days
    if (value === previous) return
    let expiring
    try {
      expiring = await appSettingService.previewOrgRetentionDays(value)
    } catch (err: unknown) {
      setDays(previous)
      message.error(translateApiError(err, t('organizations.org_retention.preview_error')))
      return
    }
    if (expiring.length === 0) {
      await persist(value, previous)
      return
    }
    setDays(value)
    modal.confirm({
      title: t('organizations.org_retention.confirm_title', { days: value }),
      content: <OrgRetentionDeleteList organizations={expiring} t={t} locale={locale} />,
      okText: t('organizations.org_retention.confirm_ok'),
      okButtonProps: { danger: true },
      cancelText: t('common.cancel'),
      onOk: () => persist(value, previous), // eslint-disable-line jsdoc/require-jsdoc
      onCancel: () => setDays(previous), // eslint-disable-line jsdoc/require-jsdoc
    })
  }

  return { days, loading, save }
}
