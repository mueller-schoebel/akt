/**
 * App Setting API Service module
 *
 * Handles Super-Admin-only operations on platform-level (non-org-scoped)
 * settings (demo feature, Excel import, demo lifetime/PWA default, retention).
 */

import apiService from '@shared/services/api/apiService'
import {
  APP_SETTINGS_DEMO_FEATURE,
  APP_SETTINGS_DEMO_ORG_LIFETIME,
  APP_SETTINGS_DEMO_ORG_PWA_DEFAULT,
  APP_SETTINGS_ORG_RETENTION_DAYS,
  APP_SETTINGS_ORG_RETENTION_PREVIEW,
  APP_SETTINGS_XLSX_IMPORT,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

/**
 * Shape of the `GET`/`PUT /api/admin/settings/demo-feature` response body.
 */
interface DemoFeatureSettingResponse {
  demo_feature_enabled: boolean
}

/**
 * Shape of the `GET`/`PUT /api/admin/settings/xlsx-import` response body.
 */
interface XlsxImportSettingResponse {
  xlsx_import_enabled: boolean
}

/**
 * Shape of the `GET`/`PUT /api/admin/settings/demo-org-lifetime` response body.
 */
interface DemoOrgLifetimeSettingResponse {
  demo_org_lifetime_minutes: number
}

/** Shape of the `GET`/`PUT /api/admin/settings/demo-org-pwa-default` response body. */
interface PwaDefaultResponse {
  demo_org_pwa_default_enabled: boolean
}

/**
 * Shape of the `GET`/`PUT /api/admin/settings/org-retention-days` response body.
 */
interface OrgRetentionDaysSettingResponse {
  org_retention_days: number
}

/** A soft-deleted organization that a candidate retention window would delete immediately. */
export interface OrgRetentionPreviewOrg {
  id: string
  name: string
  slug: string
  deleted_at: string | null
}

export const appSettingService = {
  /**
   * Get whether the shared demo organization feature is currently enabled.
   *
   * Defaults to `true` server-side if the setting was never explicitly set.
   * @returns {Promise<boolean>} Whether starting a demo session is currently allowed.
   */
  getDemoFeatureEnabled: async (): Promise<boolean> => {
    const response = await apiService.get<DemoFeatureSettingResponse>(APP_SETTINGS_DEMO_FEATURE)
    return unwrapApiResponse<DemoFeatureSettingResponse>(response).demo_feature_enabled
  },

  /**
   * Enable or disable the shared demo organization feature (Super Admin only).
   *
   * Enforced server-side in `POST /api/demo/start` itself — this only
   * controls whether new demo sessions may be started, not a merely
   * cosmetic frontend flag.
   * @param {boolean} enabled - Whether the demo feature should be enabled.
   * @returns {Promise<boolean>} The updated setting value, as confirmed by the backend.
   */
  setDemoFeatureEnabled: async (enabled: boolean): Promise<boolean> => {
    const response = await apiService.put<DemoFeatureSettingResponse, { enabled: boolean }>(
      APP_SETTINGS_DEMO_FEATURE,
      { enabled }
    )
    return unwrapApiResponse<DemoFeatureSettingResponse>(response).demo_feature_enabled
  },

  /**
   * Get whether the Excel import feature is currently enabled.
   *
   * Defaults to `false` server-side if the setting was never explicitly set.
   * @returns {Promise<boolean>} Whether Excel import is currently allowed.
   */
  getXlsxImportEnabled: async (): Promise<boolean> => {
    const response = await apiService.get<XlsxImportSettingResponse>(APP_SETTINGS_XLSX_IMPORT)
    return unwrapApiResponse<XlsxImportSettingResponse>(response).xlsx_import_enabled
  },

  /**
   * Enable or disable the Excel import feature (Super Admin only).
   * @param {boolean} enabled - Whether the Excel import feature should be enabled.
   * @returns {Promise<boolean>} The updated setting value, as confirmed by the backend.
   */
  setXlsxImportEnabled: async (enabled: boolean): Promise<boolean> => {
    const response = await apiService.put<XlsxImportSettingResponse, { enabled: boolean }>(
      APP_SETTINGS_XLSX_IMPORT,
      { enabled }
    )
    return unwrapApiResponse<XlsxImportSettingResponse>(response).xlsx_import_enabled
  },

  /**
   * Get the demo org's current expiry lifetime, in minutes.
   *
   * Defaults to 60 server-side if the setting was never explicitly set.
   * @returns {Promise<number>} The demo org lifetime in minutes.
   */
  getDemoOrgLifetimeMinutes: async (): Promise<number> => {
    const response = await apiService.get<DemoOrgLifetimeSettingResponse>(
      APP_SETTINGS_DEMO_ORG_LIFETIME
    )
    return unwrapApiResponse<DemoOrgLifetimeSettingResponse>(response).demo_org_lifetime_minutes
  },

  /**
   * Set the demo org's expiry lifetime, in minutes (Super Admin only).
   * @param {number} minutes - The new lifetime, in minutes. Must be a positive integer.
   * @returns {Promise<number>} The updated lifetime, as confirmed by the backend.
   */
  setDemoOrgLifetimeMinutes: async (minutes: number): Promise<number> => {
    const response = await apiService.put<
      DemoOrgLifetimeSettingResponse,
      { demo_org_lifetime_minutes: number }
    >(APP_SETTINGS_DEMO_ORG_LIFETIME, { demo_org_lifetime_minutes: minutes })
    return unwrapApiResponse<DemoOrgLifetimeSettingResponse>(response).demo_org_lifetime_minutes
  },

  /**
   * Get whether new demo organizations start with the customer PWA enabled (default `true`).
   * @returns {Promise<boolean>} The start value of `pwa_enabled` for new demo orgs.
   */
  getDemoOrgPwaDefaultEnabled: async (): Promise<boolean> => {
    const response = await apiService.get<PwaDefaultResponse>(APP_SETTINGS_DEMO_ORG_PWA_DEFAULT)
    return unwrapApiResponse<PwaDefaultResponse>(response).demo_org_pwa_default_enabled
  },

  /**
   * Set whether new demo organizations start with the customer PWA enabled (Super Admin only).
   * @param {boolean} enabled - The new start value; existing demo orgs are unaffected.
   * @returns {Promise<boolean>} The updated value, as confirmed by the backend.
   */
  setDemoOrgPwaDefaultEnabled: async (enabled: boolean): Promise<boolean> => {
    const response = await apiService.put<PwaDefaultResponse, { enabled: boolean }>(
      APP_SETTINGS_DEMO_ORG_PWA_DEFAULT,
      { enabled }
    )
    return unwrapApiResponse<PwaDefaultResponse>(response).demo_org_pwa_default_enabled
  },

  /**
   * Get soft-deleted organizations' current restore/retention window, in days.
   *
   * Defaults to 30 server-side if the setting was never explicitly set.
   * @returns {Promise<number>} The org retention window in days.
   */
  getOrgRetentionDays: async (): Promise<number> => {
    const response = await apiService.get<OrgRetentionDaysSettingResponse>(
      APP_SETTINGS_ORG_RETENTION_DAYS
    )
    return (response as unknown as OrgRetentionDaysSettingResponse).org_retention_days
  },

  /**
   * Set soft-deleted organizations' restore/retention window, in days (Super Admin only).
   * @param {number} days - The new retention window, in days. Must be a positive integer.
   * @returns {Promise<number>} The updated retention window, as confirmed by the backend.
   */
  setOrgRetentionDays: async (days: number): Promise<number> => {
    const response = await apiService.put<
      OrgRetentionDaysSettingResponse,
      { org_retention_days: number }
    >(APP_SETTINGS_ORG_RETENTION_DAYS, { org_retention_days: days })
    return (response as unknown as OrgRetentionDaysSettingResponse).org_retention_days
  },

  /**
   * List the soft-deleted organizations a candidate retention window would hard-delete right away.
   * @param {number} days - The candidate retention window, in days.
   * @returns {Promise<OrgRetentionPreviewOrg[]>} Organizations that would be permanently deleted.
   */
  previewOrgRetentionDays: async (days: number): Promise<OrgRetentionPreviewOrg[]> => {
    const response = await apiService.get<{ organizations: OrgRetentionPreviewOrg[] }>(
      `${APP_SETTINGS_ORG_RETENTION_PREVIEW}?days=${days}`
    )
    return (response as unknown as { organizations: OrgRetentionPreviewOrg[] }).organizations
  },
}

export default appSettingService
