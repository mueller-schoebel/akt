import type { TFunction } from 'i18next'
import type { MessageInstance } from 'antd/es/message/interface'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { usePlatformToggle, type UsePlatformToggleResult } from '../usePlatformToggle'

interface UseDemoOrgPwaDefaultToggleProps {
  t: TFunction
  message: MessageInstance
}

/**
 * Loads and updates the Super-Admin-only "PWA enabled on new demo organizations" setting (AT-233).
 *
 * Backs a `Switch` in `PlatformSettingsBar`.
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @returns The state and `toggle` handler of {@link usePlatformToggle}.
 */
export function useDemoOrgPwaDefaultToggle({
  t,
  message,
}: UseDemoOrgPwaDefaultToggleProps): UsePlatformToggleResult {
  return usePlatformToggle({
    message,
    initial: true,
    load: appSettingService.getDemoOrgPwaDefaultEnabled,
    save: appSettingService.setDemoOrgPwaDefaultEnabled,
    messages: {
      loadError: t('organizations.demo_org_pwa_default.load_error'),
      toggleError: t('organizations.demo_org_pwa_default.toggle_error'),
      enabledSuccess: t('organizations.demo_org_pwa_default.enabled_success'),
      disabledSuccess: t('organizations.demo_org_pwa_default.disabled_success'),
    },
  })
}
