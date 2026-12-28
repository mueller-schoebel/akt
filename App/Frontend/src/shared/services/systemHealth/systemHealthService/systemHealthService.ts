/**
 * System health API service: upload capabilities and Super Admin ClamAV control.
 */

import apiService from '@shared/services/api/apiService'
import type { ClamavStatus, SystemCapabilities } from '@shared/types'
import {
  SYSTEM_CAPABILITIES,
  PLATFORM_CLAMAV,
  PLATFORM_CLAMAV_START,
  PLATFORM_CLAMAV_RESTART,
} from '@shared/constants/systemHealth'
import { unwrapApiResponse } from '@shared/utils'

/**
 * System health service (also the default export): upload capabilities and
 * Super Admin ClamAV status/control calls.
 */
export const systemHealthService = {
  /**
   * Get what the app can currently do (e.g. whether logo uploads can be scanned).
   * @returns {Promise<SystemCapabilities>} The capability flags.
   */
  getCapabilities: async (): Promise<SystemCapabilities> => {
    const response = await apiService.get<SystemCapabilities>(SYSTEM_CAPABILITIES)
    return unwrapApiResponse<SystemCapabilities>(response)
  },

  /**
   * Get the ClamAV status with diagnosed reason (Super Admin only).
   * @returns {Promise<ClamavStatus>} State and reason.
   */
  getClamavStatus: async (): Promise<ClamavStatus> => {
    const response = await apiService.get<ClamavStatus>(PLATFORM_CLAMAV)
    return unwrapApiResponse<ClamavStatus>(response)
  },

  /**
   * Start the ClamAV container (Super Admin only).
   * @returns {Promise<ClamavStatus>} The fresh status.
   */
  startClamav: async (): Promise<ClamavStatus> => {
    const response = await apiService.post<ClamavStatus, Record<string, never>>(
      PLATFORM_CLAMAV_START,
      {}
    )
    return unwrapApiResponse<ClamavStatus>(response)
  },

  /**
   * Restart the ClamAV container (Super Admin only).
   * @returns {Promise<ClamavStatus>} The fresh status.
   */
  restartClamav: async (): Promise<ClamavStatus> => {
    const response = await apiService.post<ClamavStatus, Record<string, never>>(
      PLATFORM_CLAMAV_RESTART,
      {}
    )
    return unwrapApiResponse<ClamavStatus>(response)
  },
}

export default systemHealthService
