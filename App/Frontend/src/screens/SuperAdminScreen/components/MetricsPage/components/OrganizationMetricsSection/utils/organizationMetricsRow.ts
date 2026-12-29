import type { OrganizationMetrics, OrganizationMetricsResponse } from '@shared/types'

/** One organization's figures plus the response-wide values its row needs. */
export interface OrganizationMetricsRow extends OrganizationMetrics {
  weekStarts: OrganizationMetricsResponse['weeks']
  minGroupSize: number
}
