import type { TFunction } from 'i18next'
import type { MessageInstance } from 'antd/es/message/interface'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { usePlatformToggle, type UsePlatformToggleResult } from '../usePlatformToggle'

interface UseDemoFeatureToggleProps {
  t: TFunction
  message: MessageInstance
}

/**
 * Loads and updates the Super-Admin-only "demo feature enabled" setting.
 *
 * Backs the demo-org `Switch` in `PlatformSettingsBar` (AT-152). The setting is
 * also enforced server-side in `/api/demo/start` itself, so this toggle is
 * a convenience, not the actual gate.
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @returns The state and `toggle` handler of {@link usePlatformToggle}.
 */
export function useDemoFeatureToggle({
  t,
  message,
}: UseDemoFeatureToggleProps): UsePlatformToggleResult {
  return usePlatformToggle({
    message,
    initial: false,
    load: appSettingService.getDemoFeatureEnabled,
    save: appSettingService.setDemoFeatureEnabled,
    messages: {
      loadError: t('organizations.demo_feature.load_error'),
      toggleError: t('organizations.demo_feature.toggle_error'),
      enabledSuccess: t('organizations.demo_feature.enabled_success'),
      disabledSuccess: t('organizations.demo_feature.disabled_success'),
    },
  })
}
