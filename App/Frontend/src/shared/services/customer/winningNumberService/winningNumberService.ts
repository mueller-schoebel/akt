/**
 * Customer Winning Numbers API Service module
 *
 * Handles API operations related to lottery ticket winning numbers.
 */

import apiService from '@shared/services/api/apiService'
import type { Customer, WinningNumber } from '@shared/types'
import {
  CUSTOMERS_RETRIEVE,
  CUSTOMERS_WINNING_NUMBERS_CREATE,
  CUSTOMERS_WINNING_NUMBERS_DELETE,
  CUSTOMERS_WINNING_NUMBERS_SEARCH,
  CUSTOMERS_WINNING_NUMBERS_BY_YEAR,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

export const winningNumberService = {
  /**
   * Assign a winning lottery number to a customer.
   *
   * Takes over the blank ticket with this number, or creates a new entry if there is none.
   * Automatically fetches and returns the updated customer object.
   * @param {number} customerId - The customer to assign number to
   * @param {Partial<WinningNumber>} data - Winning number data (number and year required)
   * @returns {Promise<Customer>} Updated customer with new winning number included
   * @throws {ApiError} If customer not found, number invalid, or duplicate assignment
   * @example
   * ```typescript
   * const updated = await winningNumberService.addWinningNumber(42, {
   *   number: 5,
   *   year: 2025
   * });
   * ```
   */
  addWinningNumber: async (customerId: number, data: Partial<WinningNumber>): Promise<Customer> => {
    await apiService.post(CUSTOMERS_WINNING_NUMBERS_CREATE(customerId), data)
    // Fetch updated customer to include new winning number
    const response = await apiService.get(CUSTOMERS_RETRIEVE(customerId))
    return unwrapApiResponse<Customer>(response)
  },

  /**
   * Remove a winning number from a customer.
   *
   * A generated ticket becomes blank again and keeps its QR code; any other number is deleted.
   * @param {number} winningNumberId - The WinningNumber ID to remove
   * @returns {Promise<void>}
   * @throws {ApiError} If winning number not found
   * @example
   * ```typescript
   * await winningNumberService.removeWinningNumber(15);
   * ```
   */
  removeWinningNumber: async (winningNumberId: number): Promise<void> => {
    await apiService.delete(CUSTOMERS_WINNING_NUMBERS_DELETE(winningNumberId))
  },

  /**
   * Get all customers with winning numbers in a specific year.
   *
   * Retrieves customers who have valid lottery numbers for the given year.
   * @param {number} year - The tombola year
   * @returns {Promise<Customer[]>} Array of customers with winning numbers in that year
   * @example
   * ```typescript
   * const customersFor2025 = await winningNumberService.getCustomersByYear(2025);
   * console.log(customersFor2025); // All customers with 2025 winning numbers
   * ```
   */
  getCustomersByYear: async (year: number): Promise<Customer[]> => {
    const response = await apiService.get(CUSTOMERS_WINNING_NUMBERS_BY_YEAR(year))
    const winningNumbers = unwrapApiResponse<Array<{ customer: Customer }>>(response)
    // Extract unique customers from winning numbers
    const customerMap = new Map<number, Customer>()
    winningNumbers.forEach((wn) => {
      if (wn.customer && !customerMap.has(wn.customer.id)) {
        customerMap.set(wn.customer.id, wn.customer)
      }
    })
    return Array.from(customerMap.values())
  },

  /**
   * Search for customer by winning lottery number.
   *
   * Finds the customer who holds a specific ticket number in a given year.
   * @param {number} number - The lottery ticket number to search for
   * @param {number} year - The tombola year
   * @returns {Promise<Customer | null>} The customer if found, null otherwise
   * @example
   * ```typescript
   * const winner = await winningNumberService.findCustomerByWinningNumber(23, 2025);
   * if (winner) {
   *   console.log(`${winner.first_name} won with ticket #23`);
   * }
   * ```
   */
  findCustomerByWinningNumber: async (number: number, year: number): Promise<Customer | null> => {
    try {
      const response = await apiService.get(
        `${CUSTOMERS_WINNING_NUMBERS_SEARCH}?number=${number}&year=${year}`
      )
      return unwrapApiResponse<Customer>(response)
    } catch {
      return null
    }
  },
}

export default winningNumberService
