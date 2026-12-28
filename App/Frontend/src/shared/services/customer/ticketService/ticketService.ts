/**
 * Ticket API Service module
 *
 * Admin view of a year's tickets (winning numbers) — blank and assigned —
 * and their claim QR codes. QR images are always rendered by the backend,
 * with the same renderer the print-shop export uses.
 */

import apiService from '@shared/services/api/apiService'
import type {
  QrCodeFormat,
  WinningNumber,
  WinningNumberListResponse,
  WinningNumberStatus,
} from '@shared/types'
import { saveBlob, unwrapApiResponse } from '@shared/utils'
import {
  CUSTOMERS_WINNING_NUMBERS_BULK,
  CUSTOMERS_WINNING_NUMBERS_LIST,
} from '@shared/constants/api'

/**
 * Builds the QR code endpoint for one ticket.
 * @param winningNumberId - The ticket ID.
 * @returns `/api/customers/winning-numbers/<id>/qr`.
 */
const qrCodeUrl = (winningNumberId: number) =>
  `${CUSTOMERS_WINNING_NUMBERS_LIST}/${winningNumberId}/qr`

export const ticketService = {
  /**
   * List a year's tickets with their claim URLs.
   *
   * Signature matches `EntityListService.getAll` plus a trailing status filter.
   * @param page - 1-based page
   * @param perPage - Page size (max 100)
   * @param search - Ticket number prefix
   * @param year - Tombola year (backend defaults to the current year)
   * @param sortBy - `number` or `created_at`
   * @param sortOrder - Sort direction
   * @param status - `all`, `assigned` or `unassigned`
   * @returns The page of tickets
   */
  getAll: async (
    page: number = 1,
    perPage: number = 50,
    search?: string,
    year?: number,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
    status: WinningNumberStatus = 'all'
  ): Promise<WinningNumberListResponse> => {
    const params = new URLSearchParams({ page: page.toString(), per_page: perPage.toString() })
    if (search) params.append('search', search)
    if (year !== undefined) params.append('year', year.toString())
    if (status !== 'all') params.append('status', status)
    if (sortBy) {
      params.append('sort_by', sortBy)
      if (sortOrder) params.append('sort_order', sortOrder)
    }
    const response = await apiService.get(`${CUSTOMERS_WINNING_NUMBERS_LIST}?${params.toString()}`)
    return unwrapApiResponse<WinningNumberListResponse>(response)
  },

  /**
   * Bulk-generate blank tickets 1..count for a year, before any customer exists.
   * @param year - The tombola year
   * @param count - How many tickets to create
   * @returns The number of tickets created
   * @throws {ApiError} `winning_number.bulk_already_generated`, `winning_number.bulk_count_invalid`
   */
  bulkGenerate: async (year: number, count: number): Promise<number> => {
    const response = await apiService.post(CUSTOMERS_WINNING_NUMBERS_BULK, { year, count })
    return unwrapApiResponse<{ created: number }>(response).created
  },

  /**
   * Fetch a ticket's QR code image for inline preview.
   * @param winningNumberId - The ticket ID
   * @param format - `png` (default) or `svg`
   * @returns The image
   */
  getQrCodeBlob: async (winningNumberId: number, format: QrCodeFormat = 'png'): Promise<Blob> => {
    const { blob } = await apiService.getBlob(qrCodeUrl(winningNumberId), {
      params: { format, download: 0 },
    })
    return blob
  },

  /**
   * Download a ticket's QR code as `los_<year>_<number>.<format>`.
   * @param ticket - The ticket
   * @param format - `png` or `svg`
   */
  downloadQrCode: async (
    ticket: Pick<WinningNumber, 'id' | 'number' | 'year'>,
    format: QrCodeFormat
  ): Promise<void> => {
    const { blob, filename } = await apiService.getBlob(qrCodeUrl(ticket.id), {
      params: { format },
    })
    saveBlob(blob, filename ?? `los_${ticket.year}_${ticket.number}.${format}`)
  },
}

export default ticketService
