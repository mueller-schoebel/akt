/**
 * Year Metadata API Service module
 *
 * Handles year-specific configuration like lottery constraints and draw parameters.
 */

import apiService from '@shared/services/api/apiService'
import type { YearMetadata, YearMetadataFormData } from '@shared/types'
import {
  YEAR_METADATA_RETRIEVE,
  YEAR_METADATA_CREATE,
  YEAR_METADATA_UPDATE,
  YEAR_METADATA_DELETE,
} from '@shared/constants/api'
import { isApiError, unwrapApiResponse } from '@shared/utils'

const yearMetadataService = {
  /**
   * Get metadata configuration for a specific year.
   *
   * Retrieves draw constraints and parameters like max double winners, highest ticket number.
   * @param {number} year - The tombola year
   * @returns {Promise<YearMetadata | null>} Year metadata, or null if not yet configured
   * @example
   * ```typescript
   * const metadata = await yearMetadataService.getMetadata(2025);
   * if (metadata) {
   *   console.log(metadata.highest_ticket_number); // Max ticket number
   * }
   * ```
   */
  getMetadata: async (year: number): Promise<YearMetadata | null> => {
    try {
      const response = await apiService.get(YEAR_METADATA_RETRIEVE(year))
      return unwrapApiResponse<YearMetadata>(response)
    } catch (error: unknown) {
      // Branch on the HTTP status and the stable error_code, never on the message text.
      const isNotFound =
        isApiError(error) && (error.code === '404' || error.errorCode === 'year_metadata.not_found')

      if (isNotFound) {
        return null
      }
      throw error
    }
  },

  /**
   * Create initial metadata configuration for a year.
   *
   * Sets up draw constraints and parameters for a new tombola year.
   * @param {number} year - The tombola year
   * @param {YearMetadataFormData} data - Metadata fields (highest_ticket_number, max_double_winners, max_triple_winners)
   * @returns {Promise<YearMetadata>} The created year metadata
   * @throws {ApiError} If year already has metadata or validation fails
   * @example
   * ```typescript
   * const meta = await yearMetadataService.createMetadata(2025, {
   *   highest_ticket_number: 2400,
   *   max_double_winners: 100,
   *   max_triple_winners: 50
   * });
   * ```
   */
  createMetadata: async (year: number, data: YearMetadataFormData): Promise<YearMetadata> => {
    const response = await apiService.post(YEAR_METADATA_CREATE(year), data)
    return unwrapApiResponse<YearMetadata>(response)
  },

  /**
   * Update year metadata configuration.
   *
   * Modifies draw constraints and parameters for an existing year.
   * @param {number} year - The tombola year
   * @param {YearMetadataFormData} data - Fields to update
   * @returns {Promise<YearMetadata>} The updated year metadata
   * @throws {ApiError} If year metadata not found or validation fails
   * @example
   * ```typescript
   * const updated = await yearMetadataService.updateMetadata(2025, {
   *   max_double_winners: 120
   * });
   * ```
   */
  updateMetadata: async (year: number, data: YearMetadataFormData): Promise<YearMetadata> => {
    const response = await apiService.put(YEAR_METADATA_UPDATE(year), data)
    return unwrapApiResponse<YearMetadata>(response)
  },

  /**
   * Delete year metadata configuration.
   *
   * Removes draw configuration for a year. Only works if no draw has been executed.
   * @param {number} year - The tombola year
   * @returns {Promise<void>}
   * @throws {ApiError} If metadata not found or draws already executed for year
   * @example
   * ```typescript
   * await yearMetadataService.deleteMetadata(2025);
   * ```
   */
  deleteMetadata: async (year: number): Promise<void> => {
    await apiService.delete(YEAR_METADATA_DELETE(year))
  },
}

export default yearMetadataService
