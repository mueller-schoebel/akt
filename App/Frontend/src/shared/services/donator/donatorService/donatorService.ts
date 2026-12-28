/**
 * Donator API Service module
 *
 * Handles all donator (prize contributor/sponsor) API operations.
 * Provides methods for CRUD operations with pagination and search support.
 */

import apiService from '@shared/services/api/apiService'
import type { Donator, DonatorFormData, DonatorListResponse } from '@shared/types/donator'
import {
  DONATORS_LIST,
  DONATORS_CREATE,
  DONATORS_RETRIEVE,
  DONATORS_UPDATE,
  DONATORS_DELETE,
  DONATORS_LOGO,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

const MAX_PAGE_SIZE = 100 // backend maximum for `per_page`

const donatorService = {
  /**
   * Get all donators with pagination and search support.
   *
   * Retrieves a paginated list of donators with optional search filtering by name.
   * Used by EntityList component for displaying donator tables.
   * @param {number} [page] - Page number (1-based)
   * @param {number} [perPage] - Number of donators per page
   * @param {string} [search] - Optional search term to filter by donator name
   * @param {number} [_year] - Unused — donators aren't year-scoped; kept to match EntityList's service shape
   * @param {string} [sortBy] - Optional field to sort by (name, city, phone, email)
   * @param {'asc'|'desc'} [sortOrder] - Optional sort direction
   * @returns {Promise<DonatorListResponse>} Paginated donator list with pagination metadata
   * @example
   * ```typescript
   * const result = await donatorService.getAllDonators(1, 50, 'john', undefined, 'name', 'desc');
   * console.log(result.donators); // Array of matching donators
   * console.log(result.total_pages); // Total pages available
   * ```
   */
  getAllDonators: async (
    page: number = 1,
    perPage: number = 50,
    search?: string,
    _year?: number,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc'
  ): Promise<DonatorListResponse> => {
    const params = new URLSearchParams({
      page: page.toString(),
      per_page: perPage.toString(),
    })

    if (search) {
      params.append('search', search)
    }
    if (sortBy) {
      params.append('sort_by', sortBy)
      if (sortOrder) params.append('sort_order', sortOrder)
    }

    const response = await apiService.get(`${DONATORS_LIST}?${params.toString()}`)
    return unwrapApiResponse<DonatorListResponse>(response)
  },

  /**
   * Get every donator by walking all pages (AT-226: dropdowns need them all).
   * @returns {Promise<Donator[]>} All donators in the backend's default order
   */
  getAllDonatorsUnpaged: async (): Promise<Donator[]> => {
    const all: Donator[] = []
    let totalPages = 1
    for (let page = 1; page <= totalPages; page += 1) {
      const response = await donatorService.getAllDonators(page, MAX_PAGE_SIZE)
      all.push(...(response.donators || []))
      totalPages = response.total_pages ?? 1
    }
    return all
  },

  /**
   * Get a single donator by ID.
   *
   * Retrieves complete donator information including contact details.
   * @param {number} id - The donator ID
   * @returns {Promise<Donator>} The donator object
   * @throws {ApiError} If donator not found or request fails
   * @example
   * ```typescript
   * const donator = await donatorService.getDonatorById(42);
   * console.log(donator.name); // Donator's name or organization
   * ```
   */
  getDonatorById: async (id: number): Promise<Donator> => {
    const response = await apiService.get(DONATORS_RETRIEVE(id))
    return unwrapApiResponse<Donator>(response)
  },

  /**
   * Create a new donator record.
   *
   * Adds a new prize contributor (organization or individual) to the system.
   * @param {DonatorFormData} data - Form data with donator information (name required)
   * @returns {Promise<Donator>} The created donator with assigned ID
   * @throws {ApiError} If validation fails or data is invalid
   * @example
   * ```typescript
   * const newDonator = await donatorService.createDonator({
   *   name: 'Acme Corp',
   *   email: 'contact@acme.com',
   *   phone: '+49 123 456789'
   * });
   * ```
   */
  createDonator: async (data: DonatorFormData): Promise<Donator> => {
    const response = await apiService.post(DONATORS_CREATE, data)
    return unwrapApiResponse<Donator>(response)
  },

  /**
   * Update an existing donator record.
   *
   * Modifies donator information. All fields are optional - only provided fields are updated.
   * @param {number} id - The donator ID to update
   * @param {Partial<DonatorFormData>} data - Form data with fields to update
   * @returns {Promise<Donator>} The updated donator object
   * @throws {ApiError} If donator not found or validation fails
   * @example
   * ```typescript
   * const updated = await donatorService.updateDonator(42, {
   *   email: 'newemail@acme.com'
   * });
   * ```
   */
  updateDonator: async (id: number, data: Partial<DonatorFormData>): Promise<Donator> => {
    const response = await apiService.put(DONATORS_UPDATE(id), data)
    return unwrapApiResponse<Donator>(response)
  },

  /**
   * Delete a donator record.
   *
   * Removes a donator from the system. This may be restricted if donator has associated items.
   * @param {number} id - The donator ID to delete
   * @returns {Promise<void>}
   * @throws {ApiError} If donator not found or cannot be deleted (constraint violation)
   * @example
   * ```typescript
   * await donatorService.deleteDonator(42);
   * ```
   */
  deleteDonator: async (id: number): Promise<void> => {
    await apiService.delete(DONATORS_DELETE(id))
  },

  /**
   * Upload (or replace) a donator's logo.
   * @param {number} id - The donator ID.
   * @param {File} file - The logo file (PNG, JPG, or SVG, max 2MB).
   * @returns {Promise<Donator>} The updated donator, including `has_logo`.
   * @throws {ApiError} If validation, the virus scan, or the upload fails.
   */
  uploadDonatorLogo: async (id: number, file: File): Promise<Donator> => {
    const formData = new FormData()
    formData.append('file', file)
    // Content-Type must be cleared (not hardcoded to 'multipart/form-data')
    // so axios lets the browser set the boundary itself — see the fuller
    // explanation on donatorImportService.preview, which hit the same bug.
    const response = await apiService.post(DONATORS_LOGO(id), formData, {
      headers: { 'Content-Type': undefined },
    })
    return unwrapApiResponse<Donator>(response)
  },

  /**
   * Delete a donator's logo.
   * @param {number} id - The donator ID.
   * @returns {Promise<void>}
   */
  deleteDonatorLogo: async (id: number): Promise<void> => {
    await apiService.delete(DONATORS_LOGO(id))
  },

  /**
   * Fetch a donator's logo as an authenticated Blob.
   *
   * A plain `<img src>` can't carry the JWT, so callers fetch this Blob and
   * render it via `URL.createObjectURL` (see `useDonatorLogo`).
   * @param {number} id - The donator ID.
   * @returns {Promise<Blob>} The logo image bytes.
   * @throws {ApiError} 404 if the donator has no logo.
   */
  getDonatorLogoBlob: async (id: number): Promise<Blob> => {
    const { blob } = await apiService.getBlob(DONATORS_LOGO(id))
    return blob
  },
}

export default donatorService
