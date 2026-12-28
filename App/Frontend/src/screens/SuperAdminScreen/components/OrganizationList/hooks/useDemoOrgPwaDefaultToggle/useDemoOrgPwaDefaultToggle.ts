import { useEffect, useState } from 'react'
import type { TFunction } from 'i18next'
import type { MessageInstance } from 'antd/es/message/interface'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { translateApiError } from '@shared/utils'

interface UseDemoOrgPwaDefaultToggleProps {
  t: TFunction
  message: MessageInstance
}

interface UseDemoOrgPwaDefaultToggleResult {
  enabled: boolean
  loading: boolean
  toggle: (checked: boolean) => Promise<void>
}

/**
 * Loads and updates the Super-Admin-only "PWA enabled on new demo organizations" setting (AT-233).
 *
 * Backs the `Switch` in `PlatformSettingsBar`: loads the
 * current value on mount via `appSettingService.getDemoOrgPwaDefaultEnabled`, and
 * on toggle calls `appSettingService.setDemoOrgPwaDefaultEnabled`, optimistically
 * flipping the UI and reverting it if the request fails.
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @returns The current enabled state, loading flag, and a `toggle` handler for the `Switch`'s `onChange`.
 */
export function useDemoOrgPwaDefaultToggle({
  t,
  message,
}: UseDemoOrgPwaDefaultToggleProps): UseDemoOrgPwaDefaultToggleResult {
  const [enabled, setEnabled] = useState(true)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let cancelled = false
    appSettingService
      .getDemoOrgPwaDefaultEnabled()
      .then((value) => {
        if (!cancelled) setEnabled(value)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          message.error(translateApiError(err, t('organizations.demo_org_pwa_default.load_error')))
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
   * Persist a new PWA default state, optimistically updating the
   * UI and reverting it if the request fails.
   * @param checked - The new `Switch` value.
   * @returns A promise that resolves once the update (or its rollback) completes.
   */
  const toggle = async (checked: boolean) => {
    const previous = enabled
    setEnabled(checked)
    setLoading(true)
    try {
      const updated = await appSettingService.setDemoOrgPwaDefaultEnabled(checked)
      setEnabled(updated)
      message.success(
        updated
          ? t('organizations.demo_org_pwa_default.enabled_success')
          : t('organizations.demo_org_pwa_default.disabled_success')
      )
    } catch (err: unknown) {
      setEnabled(previous)
      message.error(translateApiError(err, t('organizations.demo_org_pwa_default.toggle_error')))
    } finally {
      setLoading(false)
    }
  }

  return { enabled, loading, toggle }
}
