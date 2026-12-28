/**
 * Item/Prize API Service module
 *
 * Handles all item (prize) API operations including CRUD, and delegates
 * block assignments to itemBlockService.
 */

import apiService from '@shared/services/api/apiService'
import type { Item, ItemFormData, ItemListResponse } from '@shared/types/item'
import type { ItemBlockAssignment } from '@shared/types/block'
import {
  ITEMS_LIST,
  ITEMS_CREATE,
  ITEMS_RETRIEVE,
  ITEMS_UPDATE,
  ITEMS_DELETE,
  ITEMS_BY_DONATOR,
} from '@shared/constants/api'
import { itemBlockService } from '../itemBlockService'
import { unwrapApiResponse } from '@shared/utils'

const itemService = {
  /**
   * Get all items with pagination, search, and year filtering.
   *
   * Retrieves items for the tombola with optional filtering by year and search term.
   * Used by EntityList component for displaying item tables.
   * @param {number} [page] - Page number (1-based)
   * @param {number} [perPage] - Number of items per page
   * @param {string} [search] - Optional search term (filters by item name or donator name)
   * @param {number} [year] - Optional year filter
   * @param {string} [sortBy] - Field to sort by (name, quantity, unit_price, raffle_start_day, donator_name)
   * @param {'asc'|'desc'} [sortOrder] - Sort direction
   * @returns {Promise<ItemListResponse>} Paginated items with metadata
   */
  getAll: async (
    page: number = 1,
    perPage: number = 50,
    search?: string,
    year?: number,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc'
  ): Promise<ItemListResponse> => {
    const params = new URLSearchParams({
      page: page.toString(),
      per_page: perPage.toString(),
    })

    if (search) {
      params.append('search', search)
    }
    if (year) {
      params.append('year', year.toString())
    }
    if (sortBy) {
      params.append('sort_by', sortBy)
      if (sortOrder) params.append('sort_order', sortOrder)
    }

    const response = await apiService.get<ItemListResponse>(`${ITEMS_LIST}?${params.toString()}`)
    return unwrapApiResponse<ItemListResponse>(response)
  },

  // eslint-disable-next-line jsdoc/require-jsdoc
  getAllItems: (
    page = 1,
    perPage = 50,
    search?: string,
    year?: number
  ): Promise<ItemListResponse> => itemService.getAll(page, perPage, search, year),

  /**
   * Get a single item by ID.
   *
   * Retrieves complete item information including donator and block assignments.
   * @param {number} id - The item ID
   * @returns {Promise<Item>} The item object with all associated data
   * @throws {ApiError} If item not found
   * @example
   * ```typescript
   * const item = await itemService.getItemById(7);
   * console.log(item.name); // Prize name
   * console.log(item.block_assignments); // Which blocks this item is in
   * ```
   */
  getItemById: async (id: number): Promise<Item> => {
    const response = await apiService.get<Item>(ITEMS_RETRIEVE(id))
    return unwrapApiResponse<Item>(response)
  },

  /**
   * Create a new item/prize.
   *
   * Adds a new prize to the tombola system for a specific donor and year.
   * @param {ItemFormData} data - Item information (name, quantity, donator_id, prices, days required)
   * @returns {Promise<Item>} The created item with assigned ID
   * @throws {ApiError} If validation fails or required fields missing
   * @example
   * ```typescript
   * const newItem = await itemService.createItem({
   *   name: 'Tablet',
   *   quantity: 2,
   *   donator_id: 5,
   *   raffle_start_day: 1,
   *   raffle_end_day: 24,
   *   unit_price: 299.99
   * });
   * ```
   */
  createItem: async (data: ItemFormData): Promise<Item> => {
    const response = await apiService.post<Item>(ITEMS_CREATE, data)
    return unwrapApiResponse<Item>(response)
  },

  /**
   * Update an existing item.
   *
   * Modifies item information. All fields are optional.
   * @param {number} id - The item ID to update
   * @param {Partial<ItemFormData>} data - Fields to update
   * @returns {Promise<Item>} The updated item object
   * @throws {ApiError} If item not found or validation fails
   * @example
   * ```typescript
   * const updated = await itemService.updateItem(7, {
   *   quantity: 3,
   *   notes: 'Updated inventory'
   * });
   * ```
   */
  updateItem: async (id: number, data: Partial<ItemFormData>): Promise<Item> => {
    const response = await apiService.put<Item>(ITEMS_UPDATE(id), data)
    return unwrapApiResponse<Item>(response)
  },

  /**
   * Delete an item.
   *
   * Removes an item/prize from the system. May fail if item has been drawn.
   * @param {number} id - The item ID to delete
   * @returns {Promise<void>}
   * @throws {ApiError} If item not found or cannot be deleted
   */
  delete: async (id: number): Promise<void> => {
    await apiService.delete(ITEMS_DELETE(id))
  },
  /**
   * Delete an item (deprecated).
   * @deprecated Use delete() instead.
   * @param {number} id - The item ID to delete.
   * @returns {Promise<void>}
   */
  deleteItem: (id: number): Promise<void> => itemService.delete(id),

  /**
   * Get all items from a specific donator.
   *
   * Retrieves all items/prizes donated by a particular donator, optionally filtered by year.
   * @param {number} donatorId - The donator ID
   * @param {number} [year] - Optional year filter
   * @returns {Promise<Item[]>} Array of items from the donator
   * @example
   * ```typescript
   * const donatorItems = await itemService.getItemsByDonator(5, 2025);
   * console.log(donatorItems); // All items from donator 5 in 2025
   * ```
   */
  getItemsByDonator: async (donatorId: number, year?: number): Promise<Item[]> => {
    const params = year ? `?year=${year}` : ''
    const response = await apiService.get<{ items: Item[] }>(
      `${ITEMS_BY_DONATOR(donatorId)}${params}`
    )
    const data = unwrapApiResponse<{ items: Item[] }>(response)
    return data.items
  },

  /**
   * Assign an item to a block with specific quantity.
   * @param {number} itemId - The item ID.
   * @param {number} blockId - The block ID.
   * @param {number} quantity - Assigned quantity.
   * @returns {Promise<ItemBlockAssignment>} The block assignment.
   */
  addBlockAssignment: (
    itemId: number,
    blockId: number,
    quantity: number
  ): Promise<ItemBlockAssignment> => itemBlockService.addBlockAssignment(itemId, blockId, quantity),

  /**
   * Remove a block assignment.
   * @param {number} assignmentId - The block assignment ID.
   * @returns {Promise<void>}
   */
  removeBlockAssignment: (assignmentId: number): Promise<void> =>
    itemBlockService.removeBlockAssignment(assignmentId),
}

export default itemService
