/**
 * Export Service module
 *
 * Handles downloading and exporting tombola data (results, assignments, etc) as Excel or ZIP files.
 */

import axios from 'axios'
import { getEnvConfig, getFilenameFromContentDisposition, saveBlob } from '@shared/utils'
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
 * @throws {Error} If download fails or network error occurs
 * @example
 * ```typescript
 * await downloadDrawExports(2025);
 * // Triggers download: tombola_2025.zip
 * ```
 */
export async function downloadDrawExports(year?: number): Promise<void> {
  const url =
    year !== undefined
      ? `${config.apiBaseUrl}${EXPORTS_DRAWS(year)}`
      : `${config.apiBaseUrl}${EXPORTS_DRAWS_ALL}`
  const token = getAccessToken()

  const response = await axios.get(url, {
    responseType: 'blob',
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  })

  const blob = new Blob([response.data], { type: 'application/zip' })
  const cd = response.headers['content-disposition']
  const filename =
    getFilenameFromContentDisposition(typeof cd === 'string' ? cd : undefined) ??
    `tombola_${year ?? 'export'}.zip`
  saveBlob(blob, filename)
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
 */
export async function downloadIndividualExport(
  year: number,
  type: string,
  lang: string
): Promise<void> {
  const url = `${config.apiBaseUrl}${EXPORTS_DOWNLOAD(year, type)}?lang=${lang}`
  const token = getAccessToken()

  const response = await axios.get(url, {
    responseType: 'blob',
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  })

  // Determine standard Excel MIME type (or fall back to server content-type)
  const contentType = response.headers['content-type']
  const mimeType =
    typeof contentType === 'string'
      ? contentType
      : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  const blob = new Blob([response.data], { type: mimeType })
  const cd = response.headers['content-disposition']
  const filename =
    getFilenameFromContentDisposition(typeof cd === 'string' ? cd : undefined) ??
    `tombola_${year}_${type}.xlsx`
  saveBlob(blob, filename)
}

/**
 * Download the print-shop Excel list (number, claim_secret, claim URL, QR image) for a year.
 * @param year - The tombola year
 * @throws {ApiError} E.g. `export.public_base_url_not_configured`
 */
export async function downloadPrintShopExport(year: number): Promise<void> {
  const { blob, filename } = await apiService.getBlob(EXPORTS_PRINT_SHOP(year))
  saveBlob(blob, filename ?? `tombola_${year}_druckerei.xlsx`)
}

/**
 * Download every ticket's QR code for a year as PNGs bundled in one ZIP.
 * @param year - The tombola year
 * @throws {ApiError} E.g. `export.no_winning_numbers`
 */
export async function downloadPrintShopQrZip(year: number): Promise<void> {
  const { blob, filename } = await apiService.getBlob(`${EXPORTS_PRINT_SHOP(year)}/qr-zip`)
  saveBlob(blob, filename ?? `tombola_${year}_qr_codes.zip`)
}

export default {
  downloadDrawExports,
  getExportTypes,
  downloadIndividualExport,
  downloadPrintShopExport,
  downloadPrintShopQrZip,
}
