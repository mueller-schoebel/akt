/**
 * Customer API Service module
 *
 * Handles all customer (participant/winner) API operations including CRUD,
 * and delegates winning number management to winningNumberService.
 */

import apiService from '@shared/services/api/apiService'
import type { Customer, CustomerFormData, CustomerListResponse, WinningNumber } from '@shared/types'
import {
  CUSTOMERS_LIST,
  CUSTOMERS_CREATE,
  CUSTOMERS_RETRIEVE,
  CUSTOMERS_UPDATE,
  CUSTOMERS_DELETE,
  CUSTOMERS_ACCEPT_CONTACT_CHANGE,
  CUSTOMERS_REJECT_CONTACT_CHANGE,
} from '@shared/constants/api'
import { winningNumberService } from '../winningNumberService'
import { unwrapApiResponse } from '@shared/utils'

const customerService = {
  /**
   * Get all customers with pagination, search, and year filtering.
   *
   * Retrieves customers with optional filtering and pagination.
   * Used for EntityList component to display customer tables.
   * @param {number} [page] - Page number (1-based)
   * @param {number} [perPage] - Number of customers per page
   * @param {string} [search] - Optional search term (filters by first/last name)
   * @param {number} [year] - Optional year filter for customers with winning numbers
   * @param {string} [sortBy] - Optional field to sort by (name, city, phone, email)
   * @param {'asc'|'desc'} [sortOrder] - Optional sort direction
   * @returns {Promise<CustomerListResponse>} Paginated customer list with metadata
   * @example
   * ```typescript
   * const result = await customerService.getAllCustomers(1, 50, 'john', 2025, 'name', 'desc');
   * console.log(result.customers); // Matching customers
   * console.log(result.total_pages); // Pagination info
   * ```
   */
  getAllCustomers: async (
    page: number = 1,
    perPage: number = 50,
    search?: string,
    year?: number,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc'
  ): Promise<CustomerListResponse> => {
    const params = new URLSearchParams({
      page: page.toString(),
      per_page: perPage.toString(),
    })

    if (search) {
      params.append('search', search)
    }

    if (year !== undefined) {
      params.append('year', year.toString())
    }
    if (sortBy) {
      params.append('sort_by', sortBy)
      if (sortOrder) params.append('sort_order', sortOrder)
    }

    const response = await apiService.get(`${CUSTOMERS_LIST}?${params.toString()}`)
    return unwrapApiResponse<CustomerListResponse>(response)
  },

  /**
   * Get a single customer by ID.
   *
   * Retrieves complete customer information including all winning numbers.
   * @param {number} id - The customer ID
   * @returns {Promise<Customer>} The customer object with profile and winning numbers
   * @throws {ApiError} If customer not found
   */
  getCustomerById: async (id: number): Promise<Customer> => {
    const response = await apiService.get(CUSTOMERS_RETRIEVE(id))
    return unwrapApiResponse<Customer>(response)
  },

  /**
   * Create a new customer.
   *
   * Adds a new participant to the tombola system.
   * @param {CustomerFormData} data - Customer information (first/last name required)
   * @returns {Promise<Customer>} The created customer with assigned ID
   * @throws {ApiError} If validation fails or required fields missing
   */
  createCustomer: async (data: CustomerFormData): Promise<Customer> => {
    const response = await apiService.post(CUSTOMERS_CREATE, data)
    return unwrapApiResponse<Customer>(response)
  },

  /**
   * Update an existing customer.
   *
   * Modifies customer profile information. All fields are optional.
   * @param {number} id - The customer ID to update
   * @param {Partial<CustomerFormData>} data - Fields to update
   * @returns {Promise<Customer>} The updated customer object
   * @throws {ApiError} If customer not found or validation fails
   * @example
   * ```typescript
   * const updated = await customerService.updateCustomer(42, {
   *   email: 'newemail@example.com'
   * });
   * ```
   */
  updateCustomer: async (id: number, data: Partial<CustomerFormData>): Promise<Customer> => {
    const response = await apiService.put(CUSTOMERS_UPDATE(id), data)
    return unwrapApiResponse<Customer>(response)
  },

  /**
   * Delete a customer.
   *
   * Removes a customer from the system together with their winning numbers. A customer
   * with a winning number in a year that already has a draw is anonymized by the backend
   * instead; the winning numbers of drawn years stay (#985).
   * @param {number} id - The customer ID to delete
   * @returns {Promise<void>}
   * @throws {ApiError} If customer not found
   */
  deleteCustomer: async (id: number): Promise<void> => {
    await apiService.delete(CUSTOMERS_DELETE(id))
  },

  /**
   * Accept a customer's pending self-service contact change.
   * @param {number} id - The customer ID.
   * @returns {Promise<Customer>} The updated customer.
   */
  acceptContactChange: async (id: number): Promise<Customer> => {
    const response = await apiService.post(CUSTOMERS_ACCEPT_CONTACT_CHANGE(id), undefined)
    return unwrapApiResponse<Customer>(response)
  },

  /**
   * Reject a customer's pending self-service contact change.
   * @param {number} id - The customer ID.
   * @returns {Promise<Customer>} The updated customer.
   */
  rejectContactChange: async (id: number): Promise<Customer> => {
    const response = await apiService.post(CUSTOMERS_REJECT_CONTACT_CHANGE(id), undefined)
    return unwrapApiResponse<Customer>(response)
  },

  /**
   * Assign a winning lottery number to a customer.
   * @param {number} customerId - The customer ID.
   * @param {Partial<WinningNumber>} data - Winning number details.
   * @returns {Promise<Customer>} Updated customer details.
   */
  addWinningNumber: (customerId: number, data: Partial<WinningNumber>): Promise<Customer> =>
    winningNumberService.addWinningNumber(customerId, data),

  /**
   * Remove a winning number from a customer.
   * @param {number} winningNumberId - The winning number ID.
   * @returns {Promise<void>}
   */
  removeWinningNumber: (winningNumberId: number): Promise<void> =>
    winningNumberService.removeWinningNumber(winningNumberId),

  /**
   * Get all customers with winning numbers in a specific year.
   * @param {number} year - The tombola year.
   * @returns {Promise<Customer[]>} Array of customers.
   */
  getCustomersByYear: (year: number): Promise<Customer[]> =>
    winningNumberService.getCustomersByYear(year),

  /**
   * Search for customer by winning lottery number.
   * @param {number} number - The winning number.
   * @param {number} year - The tombola year.
   * @returns {Promise<Customer | null>} The customer or null.
   */
  findCustomerByWinningNumber: (number: number, year: number): Promise<Customer | null> =>
    winningNumberService.findCustomerByWinningNumber(number, year),
}

export default customerService
