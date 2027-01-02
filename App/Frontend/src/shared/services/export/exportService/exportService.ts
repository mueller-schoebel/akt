/**
 * Export Service module
 *
 * Handles downloading and exporting tombola data (results, assignments, etc) as Excel or ZIP files.
 */

import axios from 'axios'
import { getEnvConfig, saveBlob } from '@shared/utils'
import { getAccessToken } from '@shared/services/auth/tokenStoreService'
import apiService from '@shared/services/api/apiService'
import {
  EXPORTS_DRAWS,
  EXPORTS_DRAWS_ALL,
  EXPORTS_TYPES,
  EXPORTS_DOWNLOAD,
  EXPORTS_PRINT_SHOP,
} from '@shared/constants/api'

const config = getEnvConfig()

/** Building the files can take longer than the default API timeout. */
const NO_TIMEOUT = { timeout: 0 }

/**
 * Represents an available export document type.
 */
export interface ExportType {
  id: string
  name: string
  filename: string
}

/**
 * Download draw exports as a ZIP file for the specified year.
 *
 * Fetches compiled draw results and related documents bundled in a ZIP archive.
 * Automatically triggers browser download with appropriate filename.
 * @param {number} [year] - Optional year filter; if omitted, exports all available years
 * @returns {Promise<void>}
 * @throws {ApiError} If the download fails, e.g. `auth.rate_limited`
 * @example
 * ```typescript
 * await downloadDrawExports(2025);
 * // Triggers download: tombola_2025.zip
 * ```
 */
export async function downloadDrawExports(year?: number): Promise<void> {
  const url = year !== undefined ? EXPORTS_DRAWS(year) : EXPORTS_DRAWS_ALL
  const { blob, filename } = await apiService.getBlob(url, NO_TIMEOUT)
  saveBlob(blob, filename ?? `tombola_${year ?? 'export'}.zip`)
}

/**
 * Fetch available export types for a specific year, dynamically translated to the specified language.
 * @param year - The tombola year
 * @param lang - The language locale (e.g. 'de', 'en')
 * @returns Array of export metadata
 */
export async function getExportTypes(year: number, lang: string): Promise<ExportType[]> {
  const url = `${config.apiBaseUrl}${EXPORTS_TYPES(year)}?lang=${lang}`
  const token = getAccessToken()

  const response = await axios.get<ExportType[]>(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  })
  return response.data
}

/**
 * Download a single export Excel file for the specified year and type.
 * @param year - The tombola year
 * @param type - The export type ID (e.g. 'tuerchen', 'shipping')
 * @param lang - The language locale (e.g. 'de', 'en')
 * @throws {ApiError} If the download fails, e.g. `auth.rate_limited`
 */
export async function downloadIndividualExport(
  year: number,
  type: string,
  lang: string
): Promise<void> {
  const { blob, filename } = await apiService.getBlob(
    `${EXPORTS_DOWNLOAD(year, type)}?lang=${lang}`,
    NO_TIMEOUT
  )
  saveBlob(blob, filename ?? `tombola_${year}_${type}.xlsx`)
}

/**
 * Download the print-shop Excel list (number, claim_secret, claim URL, QR image) for a year.
 * @param year - The tombola year
 * @throws {ApiError} E.g. `export.public_base_url_not_configured`
 */
export async function downloadPrintShopExport(year: number): Promise<void> {
  const { blob, filename } = await apiService.getBlob(EXPORTS_PRINT_SHOP(year), NO_TIMEOUT)
  saveBlob(blob, filename ?? `tombola_${year}_druckerei.xlsx`)
}

/**
 * Download every ticket's QR code for a year as PNGs bundled in one ZIP.
 * @param year - The tombola year
 * @throws {ApiError} E.g. `export.no_winning_numbers`
 */
export async function downloadPrintShopQrZip(year: number): Promise<void> {
  const { blob, filename } = await apiService.getBlob(
    `${EXPORTS_PRINT_SHOP(year)}/qr-zip`,
    NO_TIMEOUT
  )
  saveBlob(blob, filename ?? `tombola_${year}_qr_codes.zip`)
}

export default {
  downloadDrawExports,
  getExportTypes,
  downloadIndividualExport,
  downloadPrintShopExport,
  downloadPrintShopQrZip,
}
