/**
 * Organization API Service module
 *
 * Handles Super-Admin-only operations on organizations (tenants): listing
 * with inline stats, creation (with a server-generated admin temp password),
 * soft-delete, and restore.
 */

import apiService from '@shared/services/api/apiService'
import type {
  Organization,
  OrganizationFormData,
  OrganizationCreateResponse,
  PlatformStats,
  UsageStats,
} from '@shared/types'
import {
  ORGANIZATIONS_LIST,
  ORGANIZATIONS_CREATE,
  ORGANIZATIONS_DELETE,
  ORGANIZATIONS_RESTORE,
  ORGANIZATIONS_CHECK_SLUG,
  ORGANIZATIONS_PLATFORM_STATS,
  ORGANIZATIONS_USAGE_STATS,
  ORGANIZATIONS_PWA_ENABLED,
  ORGANIZATIONS_XLSX_IMPORT,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

export const organizationService = {
  /**
   * Get all organizations (Super Admin only), including inline stats.
   *
   * The backend returns a bare JSON array — not a paginated envelope — since
   * the number of organizations (tenants) is expected to stay small.
   * @returns {Promise<Organization[]>} List of all organizations with stats.
   */
  getAll: async (): Promise<Organization[]> => {
    const response = await apiService.get<Organization[]>(ORGANIZATIONS_LIST)
    return unwrapApiResponse<Organization[]>(response)
  },

  /**
   * Create a new organization and its initial admin user (Super Admin only).
   *
   * The backend generates the admin's temporary password itself; `data`
   * must not include a password field.
   * @param {OrganizationFormData} data - Form data payload.
   * @returns {Promise<OrganizationCreateResponse>} Created organization, admin user, and the one-time temp password.
   */
  create: async (data: OrganizationFormData): Promise<OrganizationCreateResponse> => {
    const response = await apiService.post<OrganizationCreateResponse>(ORGANIZATIONS_CREATE, data)
    return unwrapApiResponse<OrganizationCreateResponse>(response)
  },

  /**
   * Soft-delete an organization (Super Admin only).
   *
   * The organization becomes restorable for 30 days before a background
   * job hard-deletes it.
   * @param {string} id - Organization UUID.
   * @returns {Promise<Organization>} The updated (soft-deleted) organization.
   */
  softDelete: async (id: string): Promise<Organization> => {
    const response = await apiService.delete<Organization>(ORGANIZATIONS_DELETE(id))
    return unwrapApiResponse<Organization>(response)
  },

  /**
   * Restore a previously soft-deleted organization (Super Admin only).
   *
   * Fails if the 30-day restore window has already expired.
   * @param {string} id - Organization UUID.
   * @returns {Promise<Organization>} The restored organization.
   */
  restore: async (id: string): Promise<Organization> => {
    const response = await apiService.post<Organization, Record<string, never>>(
      ORGANIZATIONS_RESTORE(id),
      {}
    )
    return unwrapApiResponse<Organization>(response)
  },

  /**
   * Check whether a candidate slug is currently free (Super Admin only).
   *
   * Best-effort, point-in-time check for live form feedback — creation
   * still enforces uniqueness itself regardless of what this returns.
   * @param {string} slug - Candidate slug to check.
   * @returns {Promise<boolean>} Whether the slug is free to use.
   */
  checkSlugAvailable: async (slug: string): Promise<boolean> => {
    const response = await apiService.get<{ available: boolean }>(ORGANIZATIONS_CHECK_SLUG(slug))
    return unwrapApiResponse<{ available: boolean }>(response).available
  },

  /**
   * Get platform-wide aggregate stats across every active organization (Super Admin only).
   * @returns {Promise<PlatformStats>} Total customer accounts, cross-org rate, and web push subscriber count.
   */
  getPlatformStats: async (): Promise<PlatformStats> => {
    const response = await apiService.get<PlatformStats>(ORGANIZATIONS_PLATFORM_STATS)
    return unwrapApiResponse<PlatformStats>(response)
  },

  /**
   * Get platform-wide aggregate usage stats (Super Admin only, AT-154).
   * @returns {Promise<UsageStats>} Active-org count, event counts by type, and monthly draw counts.
   */
  getUsageStats: async (): Promise<UsageStats> => {
    const response = await apiService.get<UsageStats>(ORGANIZATIONS_USAGE_STATS)
    return unwrapApiResponse<UsageStats>(response)
  },

  /**
   * Enable or disable the customer-facing PWA for one organization (Super Admin only, HAP-49).
   *
   * Enforced server-side in `resolve_public_org` itself — this is only the
   * control surface, not the actual gate.
   * @param {string} id - Organization UUID.
   * @param {boolean} enabled - Whether the PWA should be reachable for this org.
   * @returns {Promise<boolean>} The updated `pwa_enabled` value, as confirmed by the backend.
   */
  setPwaEnabled: async (id: string, enabled: boolean): Promise<boolean> => {
    const response = await apiService.put<{ pwa_enabled: boolean }, { enabled: boolean }>(
      ORGANIZATIONS_PWA_ENABLED(id),
      { enabled }
    )
    return unwrapApiResponse<{ pwa_enabled: boolean }>(response).pwa_enabled
  },

  /**
   * Override the global Excel-import setting for one organization (Super Admin only, #48).
   * @param {string} id - Organization UUID.
   * @param {boolean | null} enabled - The override; `null` follows the global setting again.
   * @returns {Promise<boolean | null>} The stored override, as confirmed by the backend.
   */
  setXlsxImportOverride: async (id: string, enabled: boolean | null): Promise<boolean | null> => {
    const response = await apiService.put<
      { xlsx_import_override: boolean | null },
      { enabled: boolean | null }
    >(ORGANIZATIONS_XLSX_IMPORT(id), { enabled })
    return unwrapApiResponse<{ xlsx_import_override: boolean | null }>(response)
      .xlsx_import_override
  },
}

export default organizationService
