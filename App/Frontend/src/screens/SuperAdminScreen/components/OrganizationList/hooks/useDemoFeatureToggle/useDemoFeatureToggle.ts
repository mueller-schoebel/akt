import { useEffect, useState } from 'react'
import type { TFunction } from 'i18next'
import type { MessageInstance } from 'antd/es/message/interface'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { translateApiError } from '@shared/utils'

interface UseDemoFeatureToggleProps {
  t: TFunction
  message: MessageInstance
}

interface UseDemoFeatureToggleResult {
  enabled: boolean
  loading: boolean
  toggle: (checked: boolean) => Promise<void>
}

/**
 * Loads and updates the Super-Admin-only "demo feature enabled" setting.
 *
 * Backs the `Switch` in `OrganizationList`'s header (AT-152): loads the
 * current value on mount via `appSettingService.getDemoFeatureEnabled`, and
 * on toggle calls `appSettingService.setDemoFeatureEnabled`, optimistically
 * flipping the UI and reverting it if the request fails. The setting is
 * also enforced server-side in `/api/demo/start` itself, so this toggle is
 * a convenience, not the actual gate.
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @returns The current enabled state, loading flag, and a `toggle` handler for the `Switch`'s `onChange`.
 */
export function useDemoFeatureToggle({
  t,
  message,
}: UseDemoFeatureToggleProps): UseDemoFeatureToggleResult {
  const [enabled, setEnabled] = useState(false)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let cancelled = false
    appSettingService
      .getDemoFeatureEnabled()
      .then((value) => {
        if (!cancelled) setEnabled(value)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          message.error(translateApiError(err, t('organizations.demo_feature.load_error')))
        }
      })
    return () => {
      cancelled = true
    }
    // Intentionally run once on mount only; t/message identity churn should not
    // re-trigger the initial load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  /**
   * Persist a new demo-feature enabled state, optimistically updating the
   * UI and reverting it if the request fails.
   * @param checked - The new `Switch` value.
   * @returns A promise that resolves once the update (or its rollback) completes.
   */
  const toggle = async (checked: boolean) => {
    const previous = enabled
    setEnabled(checked)
    setLoading(true)
    try {
      const updated = await appSettingService.setDemoFeatureEnabled(checked)
      setEnabled(updated)
      message.success(
        updated
          ? t('organizations.demo_feature.enabled_success')
          : t('organizations.demo_feature.disabled_success')
      )
    } catch (err: unknown) {
      setEnabled(previous)
      message.error(translateApiError(err, t('organizations.demo_feature.toggle_error')))
    } finally {
      setLoading(false)
    }
  }

  return { enabled, loading, toggle }
}
