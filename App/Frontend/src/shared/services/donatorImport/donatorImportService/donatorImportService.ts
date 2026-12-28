/**
 * Donator Import API Service module
 *
 * Handles the Excel donator/item import feature's preview and commit calls.
 */

import apiService from '@shared/services/api/apiService'
import type {
  DraftDonator,
  ImportCommitResult,
  ImportPreviewResponse,
} from '@shared/types/donatorImport'
import {
  DONATOR_IMPORT_COMMIT,
  DONATOR_IMPORT_PREVIEW,
  DONATOR_IMPORT_STATUS,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

/** Shape of the `GET /api/donators/import/status` response body. */
interface ImportStatusResponse {
  enabled: boolean
}

export const donatorImportService = {
  /**
   * Get whether the Excel import feature is currently enabled, as an org user.
   *
   * Deliberately NOT `appSettingService.getXlsxImportEnabled()`: that one hits
   * the Super-Admin-only `GET /api/admin/settings/xlsx-import`, which 403s for
   * every org-admin JWT — so the import button could never appear. This route
   * exposes the same flag read-only behind the `donors` feature permission.
   * @returns {Promise<boolean>} Whether the Excel import feature is enabled.
   * @throws {ApiError} If the caller lacks the `donors` permission.
   */
  getXlsxImportEnabled: async (): Promise<boolean> => {
    const response = await apiService.get<ImportStatusResponse>(DONATOR_IMPORT_STATUS)
    return unwrapApiResponse<ImportStatusResponse>(response).enabled
  },

  /**
   * Upload an xlsx workbook and get back the parsed draft donors/items, without writing anything.
   * @param {File} file - The uploaded .xlsx file.
   * @returns {Promise<DraftDonator[]>} The parsed draft donors, each with its draft items.
   * @throws {ApiError} If the file is unreadable, the "2026" sheet is missing, or the feature is disabled.
   */
  preview: async (file: File): Promise<DraftDonator[]> => {
    const formData = new FormData()
    formData.append('file', file)
    // apiService's underlying axios instance sets a default 'Content-Type:
    // application/json' header, which forces JSON-stringification of any
    // request body — including FormData — unless a request explicitly
    // clears it. Setting it to `undefined` here (rather than omitting the
    // header, or hardcoding 'multipart/form-data') is what actually lets
    // axios detect the FormData and hand off to the browser, which sets
    // the correct 'multipart/form-data; boundary=...' header itself.
    // Verified against a real backend: without this, the request body is a
    // JSON-stringified FormData rc-upload UID (e.g. '{"file":{"uid":"..."}}'),
    // and the server never receives a file — MSW-mocked tests can't catch
    // this, since they only check that the URL was hit, not the body's
    // actual wire encoding.
    const response = await apiService.post<ImportPreviewResponse, FormData>(
      DONATOR_IMPORT_PREVIEW,
      formData,
      { headers: { 'Content-Type': undefined } }
    )
    return unwrapApiResponse<ImportPreviewResponse>(response).donors
  },

  /**
   * Commit a (possibly admin-edited) set of draft donors/items for the given year.
   * @param {DraftDonator[]} donors - The draft donors to persist, from a prior `preview()` call.
   * @param {number} year - The target raffle year for the created items.
   * @returns {Promise<ImportCommitResult>} How many donators/items were created.
   * @throws {ApiError} If the payload is invalid or the feature is disabled.
   */
  commit: async (donors: DraftDonator[], year: number): Promise<ImportCommitResult> => {
    const response = await apiService.post<
      ImportCommitResult,
      { donors: DraftDonator[]; year: number }
    >(DONATOR_IMPORT_COMMIT, { donors, year })
    return unwrapApiResponse<ImportCommitResult>(response)
  },
}

export default donatorImportService
