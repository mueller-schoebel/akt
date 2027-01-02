import type { TFunction } from 'i18next'
import type { MessageInstance } from 'antd/es/message/interface'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { usePlatformToggle, type UsePlatformToggleResult } from '../usePlatformToggle'

interface UseXlsxImportFeatureToggleProps {
  t: TFunction
  message: MessageInstance
}

/**
 * Loads and updates the Super-Admin-only "Excel import enabled" setting.
 *
 * Backs a `Switch` in `PlatformSettingsBar`.
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @returns The state and `toggle` handler of {@link usePlatformToggle}.
 */
export function useXlsxImportFeatureToggle({
  t,
  message,
}: UseXlsxImportFeatureToggleProps): UsePlatformToggleResult {
  return usePlatformToggle({
    message,
    initial: false,
    load: appSettingService.getXlsxImportEnabled,
    save: appSettingService.setXlsxImportEnabled,
    messages: {
      loadError: t('organizations.xlsx_import.load_error'),
      toggleError: t('organizations.xlsx_import.toggle_error'),
      enabledSuccess: t('organizations.xlsx_import.enabled_success'),
      disabledSuccess: t('organizations.xlsx_import.disabled_success'),
    },
  })
}
