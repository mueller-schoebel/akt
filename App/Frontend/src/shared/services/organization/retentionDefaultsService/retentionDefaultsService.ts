import apiService from '@shared/services/api/apiService'
import { APP_SETTINGS_RETENTION_DEFAULTS } from '@shared/constants/api'
import type { RetentionDefaults } from '@shared/types/organization'
import { unwrapApiResponse } from '@shared/utils'

/**
 * Platform default retention for customer/donor personal data (AT-208).
 * Super-Admin-only; split from `appSettingService` to keep both files
 * under the 200-line limit.
 */
export const retentionDefaultsService = {
  /**
   * Get the platform default retention, in months.
   * @returns Defaults used by organizations without their own override.
   */
  getRetentionDefaults: async (): Promise<RetentionDefaults> => {
    const response = await apiService.get<RetentionDefaults>(APP_SETTINGS_RETENTION_DEFAULTS)
    return unwrapApiResponse<RetentionDefaults>(response)
  },

  /**
   * Set the platform default retention.
   * @param values - Months per group (0 = never, else 12-120).
   * @returns The values as confirmed by the backend.
   */
  setRetentionDefaults: async (values: RetentionDefaults): Promise<RetentionDefaults> => {
    const response = await apiService.put<RetentionDefaults, RetentionDefaults>(
      APP_SETTINGS_RETENTION_DEFAULTS,
      values
    )
    return unwrapApiResponse<RetentionDefaults>(response)
  },
}

export default retentionDefaultsService
