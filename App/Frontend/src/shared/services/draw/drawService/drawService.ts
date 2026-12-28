/**
 * Draw/Raffle API Service module
 *
 * Service for tombola draw operations including execution, retrieval, and management
 * of draw results and assignments.
 */

import apiService from '@shared/services/api/apiService'
import type { DrawResult, DrawRequest, DrawAssignment } from '@shared/types/draw'
import {
  DRAWS_EXECUTE,
  DRAWS_LATEST,
  DRAWS_ALL,
  DRAWS_BY_ID,
  DRAW_ASSIGNMENTS_UPDATE,
  DRAW_ASSIGNMENT_ACCEPT_CHANGE,
  DRAW_ASSIGNMENT_REJECT_CHANGE,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

/**
 * Service for tombola draw operations.
 *
 * Handles draw execution, result retrieval, and assignment management.
 */
class DrawService {
  /**
   * Execute a tombola draw for the specified year.
   *
   * Runs the draw algorithm to assign all available items to winning ticket numbers
   * for the given year, respecting constraints like max double/triple winners.
   * @param {number} year - The tombola calendar year
   * @param {DrawRequest} [request] - Optional draw parameters (force flag to skip validation)
   * @returns {Promise<DrawResult>} Result object with assignments and statistics
   * @throws {ApiError} If draw fails, validation errors found, or year has no metadata
   * @example
   * ```typescript
   * const result = await drawService.executeDraw(2025, { force: false });
   * console.log(result.results.assignments); // All prize assignments
   * ```
   */
  async executeDraw(year: number, request?: DrawRequest): Promise<DrawResult> {
    const response = await apiService.post<DrawResult>(DRAWS_EXECUTE(year), request || {})
    return unwrapApiResponse<DrawResult>(response)
  }

  /**
   * Get the most recent draw result for a year.
   *
   * Retrieves the latest completed draw, useful for displaying current draw status.
   * @param {number} year - The tombola year
   * @returns {Promise<DrawResult | null>} Latest draw result, or null if no draws exist
   * @example
   * ```typescript
   * const latest = await drawService.getLatestDraw(2025);
   * if (latest) {
   *   console.log(`Draw executed at: ${latest.draw_at}`);
   * }
   * ```
   */
  async getLatestDraw(year: number): Promise<DrawResult | null> {
    try {
      const response = await apiService.get<DrawResult>(DRAWS_LATEST(year))
      return unwrapApiResponse<DrawResult>(response)
    } catch (error: unknown) {
      const err = error as Record<string, unknown>
      const response = err.response as Record<string, unknown> | undefined
      if (err.code === '404' || response?.status === 404) {
        return null
      }
      throw error
    }
  }

  /**
   * Get all draw results for a year.
   *
   * Retrieves the complete history of all draw operations for the given year.
   * @param {number} year - The tombola year
   * @returns {Promise<{ draws: DrawResult[] }>} Object containing array of all draws
   * @example
   * ```typescript
   * const history = await drawService.getAllDraws(2025);
   * console.log(history.draws.length); // Number of times draw was executed
   * ```
   */
  async getAllDraws(year: number): Promise<{ draws: DrawResult[] }> {
    const response = await apiService.get<{ draws: DrawResult[] }>(DRAWS_ALL(year))
    return unwrapApiResponse<{ draws: DrawResult[] }>(response)
  }

  /**
   * Get a specific draw result by ID.
   *
   * Retrieves a particular draw record by its unique identifier.
   * @param {number} drawId - The draw result ID
   * @returns {Promise<DrawResult | null>} The draw result, or null if not found
   * @example
   * ```typescript
   * const draw = await drawService.getDrawById(42);
   * if (draw) {
   *   console.log(draw.results.statistics); // Draw statistics
   * }
   * ```
   */
  async getDrawById(drawId: number): Promise<DrawResult | null> {
    try {
      const response = await apiService.get<DrawResult>(DRAWS_BY_ID(drawId))
      return unwrapApiResponse<DrawResult>(response)
    } catch (error: unknown) {
      const err = error as Record<string, unknown>
      const response = err.response as Record<string, unknown> | undefined
      if (err.code === '404' || response?.status === 404) {
        return null
      }
      throw error
    }
  }

  /**
   * Update a draw assignment's details.
   *
   * Modifies assignment metadata (notes, status, delivery method) after draw completion.
   * Useful for tracking delivery status and handling special cases.
   * @param {number} assignmentId - The DrawAssignment ID to update
   * @param {object} updates - Fields to update
   * @param {string | null} [updates.notes] - Update assignment notes
   * @param {'offen' | 'verteilt' | 'problem'} [updates.status] - Update assignment status
   * @param {string} [updates.delivery_method] - Update delivery method
   * @returns {Promise<DrawAssignment>} The updated assignment object
   * @throws {ApiError} If assignment not found or update fails
   * @example
   * ```typescript
   * const updated = await drawService.updateAssignment(123, {
   *   status: 'verteilt',
   *   delivery_method: 'DPD',
   *   notes: 'Shipped on 2025-01-15'
   * });
   * ```
   */
  async updateAssignment(
    assignmentId: number,
    updates: {
      notes?: string | null
      status?: 'offen' | 'verteilt' | 'problem'
      delivery_method?: string
    }
  ): Promise<DrawAssignment> {
    const response = await apiService.patch<DrawAssignment>(
      DRAW_ASSIGNMENTS_UPDATE(assignmentId),
      updates
    )
    return unwrapApiResponse<DrawAssignment>(response)
  }

  /**
   * Accept a customer's pending delivery/address change (HAP-24).
   *
   * Applies the assignment's pending_change_request (delivery_method onto
   * the assignment, address fields into address_snapshot) and clears it.
   * @param {number} assignmentId - The DrawAssignment ID.
   * @returns {Promise<DrawAssignment>} The updated assignment.
   * @throws {ApiError} If there is no unresolved pending change, or the assignment isn't found.
   */
  async acceptPendingChange(assignmentId: number): Promise<DrawAssignment> {
    const response = await apiService.post<DrawAssignment>(
      DRAW_ASSIGNMENT_ACCEPT_CHANGE(assignmentId),
      {}
    )
    return unwrapApiResponse<DrawAssignment>(response)
  }

  /**
   * Reject a customer's pending delivery/address change (HAP-24).
   *
   * Discards the assignment's pending_change_request without applying it.
   * @param {number} assignmentId - The DrawAssignment ID.
   * @returns {Promise<DrawAssignment>} The updated assignment.
   * @throws {ApiError} If there is no unresolved pending change, or the assignment isn't found.
   */
  async rejectPendingChange(assignmentId: number): Promise<DrawAssignment> {
    const response = await apiService.post<DrawAssignment>(
      DRAW_ASSIGNMENT_REJECT_CHANGE(assignmentId),
      {}
    )
    return unwrapApiResponse<DrawAssignment>(response)
  }
}

export default new DrawService()
