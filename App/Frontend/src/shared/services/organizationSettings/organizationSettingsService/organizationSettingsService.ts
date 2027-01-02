import apiService from '@shared/services/api/apiService'
import {
  ORGANIZATION_CURRENCY,
  ORGANIZATION_RETENTION,
  ORGANIZATION_RETENTION_PREVIEW,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'
import type {
  OrganizationRetention,
  OrganizationRetentionUpdate,
  RetentionPreview,
} from '@shared/types/organization'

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
   * Preview new retention periods without saving them.
   * @param values - Months per group; `null` means the platform default, `0` never.
   * @returns Whether a period gets shorter and how many people are due.
   */
  previewRetention: async (values: OrganizationRetentionUpdate): Promise<RetentionPreview> => {
    const customer = values.customer_retention_months ?? 'default'
    const donor = values.donor_retention_months ?? 'default'
    const response = await apiService.get<RetentionPreview>(
      `${ORGANIZATION_RETENTION_PREVIEW}?customer_retention_months=${customer}&donor_retention_months=${donor}`
    )
    return unwrapApiResponse<RetentionPreview>(response)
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
