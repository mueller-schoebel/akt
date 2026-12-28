/**
 * Dashboard API Service module
 *
 * Fetches the org-admin dashboard's aggregate breakdowns (HAP-29).
 */

import apiService from '@shared/services/api/apiService'
import type { DashboardDeliveryByDay, DashboardProgress, DashboardStats } from '@shared/types'
import {
  DASHBOARD_DELIVERY_BY_DAY,
  DASHBOARD_PROGRESS,
  DASHBOARD_STATS,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

const dashboardService = {
  /**
   * Get the org-admin dashboard's aggregate breakdowns.
   * @param {number} [year] - If given, scopes the fulfillment/delivery-method
   *   breakdowns to this year. The registration breakdown is always org-wide.
   * @returns {Promise<DashboardStats>} The dashboard's breakdowns.
   * @example
   * ```typescript
   * const stats = await dashboardService.getStats(2026);
   * ```
   */
  getStats: async (year?: number): Promise<DashboardStats> => {
    const response = await apiService.get(DASHBOARD_STATS(year))
    return unwrapApiResponse<DashboardStats>(response)
  },

  /**
   * Get the dashboard's KPI row for one year (#1097): prizes, draw, and delivery progress.
   * @param {number} year - The tombola year.
   * @returns {Promise<DashboardProgress>} The year's aggregate KPIs.
   * @example
   * ```typescript
   * const progress = await dashboardService.getProgress(2026);
   * ```
   */
  getProgress: async (year: number): Promise<DashboardProgress> => {
    const response = await apiService.get(DASHBOARD_PROGRESS(year))
    return unwrapApiResponse<DashboardProgress>(response)
  },

  /**
   * Get the delivery chart for one year (#1098): units per Advent door day and status.
   * @param {number} year - The tombola year.
   * @returns {Promise<DashboardDeliveryByDay>} 24 days of unit counts plus units without a winner.
   * @example
   * ```typescript
   * const { days } = await dashboardService.getDeliveryByDay(2026);
   * ```
   */
  getDeliveryByDay: async (year: number): Promise<DashboardDeliveryByDay> => {
    const response = await apiService.get(DASHBOARD_DELIVERY_BY_DAY(year))
    return unwrapApiResponse<DashboardDeliveryByDay>(response)
  },
}

export default dashboardService
