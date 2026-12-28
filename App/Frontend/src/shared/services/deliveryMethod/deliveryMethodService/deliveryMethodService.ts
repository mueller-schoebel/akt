/**
 * Delivery Method API Service module
 *
 * Service for managing delivery methods (shipping/distribution methods) for prizes.
 */

import apiService from '@shared/services/api/apiService'
import {
  DELIVERY_METHODS_LIST,
  DELIVERY_METHODS_CREATE,
  DELIVERY_METHODS_DELETE,
} from '@shared/constants/api'

/**
 * Represents a delivery method (Versandart) for distributing prizes.
 */
export interface DeliveryMethod {
  id: number
  year: number
  name: string
  is_default: boolean
  created_at: string
}

/**
 * Form data for creating a custom delivery method.
 */
export interface DeliveryMethodCreate {
  name: string
}

/**
 * Service for managing delivery methods.
 *
 * Handles creation, retrieval, and deletion of delivery methods for each tombola year.
 */
class DeliveryMethodService {
  /**
   * Get all delivery methods configured for a specific year.
   *
   * Retrieves the list of available shipping/distribution methods for the given year.
   * @param {number} year - The tombola year
   * @returns {Promise<DeliveryMethod[]>} Array of delivery methods for the year
   * @example
   * ```typescript
   * const methods = await deliveryMethodService.getAllForYear(2025);
   * console.log(methods.map(m => m.name)); // Display method names
   * ```
   */
  async getAllForYear(year: number): Promise<DeliveryMethod[]> {
    const response = await apiService.get<DeliveryMethod[]>(DELIVERY_METHODS_LIST(year))
    return response.data
  }

  /**
   * Create a custom delivery method for a year.
   *
   * Adds a new delivery/shipping method option (e.g., "FedEx", "Pickup at Store").
   * @param {number} year - The tombola year
   * @param {DeliveryMethodCreate} data - Method creation data (name required)
   * @returns {Promise<DeliveryMethod>} The created delivery method
   * @throws {ApiError} If method name is invalid or duplicate
   * @example
   * ```typescript
   * const method = await deliveryMethodService.createCustomMethod(2025, {
   *   name: 'Pickup at Store'
   * });
   * ```
   */
  async createCustomMethod(year: number, data: DeliveryMethodCreate): Promise<DeliveryMethod> {
    const response = await apiService.post<DeliveryMethod>(DELIVERY_METHODS_CREATE(year), data)
    return response.data
  }

  /**
   * Delete a custom delivery method.
   *
   * Removes a delivery method option. System default methods cannot be deleted.
   * @param {number} methodId - The delivery method ID to delete
   * @returns {Promise<void>}
   * @throws {ApiError} If method not found or is a system default
   * @example
   * ```typescript
   * await deliveryMethodService.deleteCustomMethod(42);
   * ```
   */
  async deleteCustomMethod(methodId: number): Promise<void> {
    await apiService.delete(DELIVERY_METHODS_DELETE(methodId))
  }

  /**
   * Get method names only (suitable for dropdown lists).
   *
   * Retrieves only the display names of delivery methods, useful for UI dropdowns.
   * @param {number} year - The tombola year
   * @returns {Promise<string[]>} Array of method names
   * @example
   * ```typescript
   * const names = await deliveryMethodService.getMethodNames(2025);
   * // Use in select dropdown: ['DHL', 'DPD', 'Pickup']
   * ```
   */
  async getMethodNames(year: number): Promise<string[]> {
    const methods = await this.getAllForYear(year)
    return methods.map((m) => m.name)
  }
}

export default new DeliveryMethodService()
