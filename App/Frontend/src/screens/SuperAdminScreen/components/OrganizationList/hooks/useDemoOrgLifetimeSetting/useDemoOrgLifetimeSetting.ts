import { useEffect, useState } from 'react'
import type { TFunction } from 'i18next'
import type { MessageInstance } from 'antd/es/message/interface'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { translateApiError } from '@shared/utils'

interface UseDemoOrgLifetimeSettingProps {
  t: TFunction
  message: MessageInstance
}

interface UseDemoOrgLifetimeSettingResult {
  minutes: number | null
  loading: boolean
  save: (minutes: number) => Promise<void>
}

/**
 * Loads and updates the Super-Admin-only "demo org lifetime" setting (AT-215).
 *
 * Backs an `InputNumber` in `OrganizationList`'s header: loads the current
 * value on mount via `appSettingService.getDemoOrgLifetimeMinutes`, and on
 * save calls `appSettingService.setDemoOrgLifetimeMinutes`, reverting the
 * displayed value if the request fails. The expire-demo-org background job
 * still only polls every 5 minutes, so a very short configured lifetime can
 * leave a demo org live up to ~5 extra minutes past its nominal expiry.
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @returns The current lifetime in minutes (`null` until loaded), a loading flag, and a `save` handler.
 */
export function useDemoOrgLifetimeSetting({
  t,
  message,
}: UseDemoOrgLifetimeSettingProps): UseDemoOrgLifetimeSettingResult {
  const [minutes, setMinutes] = useState<number | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    appSettingService
      .getDemoOrgLifetimeMinutes()
      .then((value) => {
        if (!cancelled) setMinutes(value)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          message.error(translateApiError(err, t('organizations.demo_org_lifetime.load_error')))
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
    // Intentionally run once on mount only — t/message identity churn should
    // not re-trigger the initial load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  /**
   * Persist a new demo org lifetime, reverting the displayed value if the
   * request fails.
   * @param value - The new lifetime, in minutes.
   * @returns A promise that resolves once the update (or its rollback) completes.
   */
  const save = async (value: number) => {
    const previous = minutes
    setMinutes(value)
    setLoading(true)
    try {
      const updated = await appSettingService.setDemoOrgLifetimeMinutes(value)
      setMinutes(updated)
      message.success(t('organizations.demo_org_lifetime.save_success'))
    } catch (err: unknown) {
      setMinutes(previous)
      message.error(translateApiError(err, t('organizations.demo_org_lifetime.save_error')))
    } finally {
      setLoading(false)
    }
  }

  return { minutes, loading, save }
}
