import apiService from '@shared/services/api/apiService'
import { ORGANIZATION_CURRENCY, ORGANIZATION_RETENTION } from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'
import type { OrganizationRetention, OrganizationRetentionUpdate } from '@shared/types/organization'

/**
 * Self-service organization settings (AT-200) — actions an org-admin
 * takes on their own organization, distinct from `organizationService`
 * (Super-Admin-only, arbitrary organization by id).
 */
export const organizationSettingsService = {
  /**
   * Set the calling admin's own organization's currency.
   * @param currency - ISO 4217 currency code.
   * @returns The updated currency.
   */
  updateCurrency: async (currency: string): Promise<{ currency: string }> => {
    const response = await apiService.put<{ currency: string }, { currency: string }>(
      ORGANIZATION_CURRENCY,
      { currency }
    )
    return response.data
  },

  /**
   * Load the organization's retention settings plus the read-only preview (AT-208).
   * @returns The settings, platform defaults, limits and affected counts.
   */
  getRetention: async (): Promise<OrganizationRetention> => {
    const response = await apiService.get<OrganizationRetention>(ORGANIZATION_RETENTION)
    return unwrapApiResponse<OrganizationRetention>(response)
  },

  /**
   * Save the organization's retention settings (AT-208).
   * @param values - Months per group; `null` resets to the platform default, `0` means never.
   * @returns The updated settings with a fresh preview.
   */
  updateRetention: async (values: OrganizationRetentionUpdate): Promise<OrganizationRetention> => {
    const response = await apiService.put<OrganizationRetention, OrganizationRetentionUpdate>(
      ORGANIZATION_RETENTION,
      values
    )
    return unwrapApiResponse<OrganizationRetention>(response)
  },
}

export default organizationSettingsService
