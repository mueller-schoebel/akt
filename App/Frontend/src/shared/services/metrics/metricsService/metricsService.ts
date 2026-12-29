/**
 * Platform metrics API service (Super Admin only, read only).
 */

import apiService from '@shared/services/api/apiService'
import type { OrganizationMetricsResponse } from '@shared/types'
import { METRICS_ORGANIZATIONS } from '@shared/constants/metrics'
import { unwrapApiResponse } from '@shared/utils'

/** Reads the figures of the Super Admin metrics page, one method per page section. */
export const metricsService = {
  /**
   * Get usage counts per organization and week.
   * @returns {Promise<OrganizationMetricsResponse>} The weeks and one row per organization.
   */
  getOrganizationMetrics: async (): Promise<OrganizationMetricsResponse> => {
    const response = await apiService.get<OrganizationMetricsResponse>(METRICS_ORGANIZATIONS)
    return unwrapApiResponse<OrganizationMetricsResponse>(response)
  },
}
