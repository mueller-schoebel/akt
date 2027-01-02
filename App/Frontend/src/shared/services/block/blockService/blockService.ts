/**
 * Block API Service module
 *
 * Handles all block (category/group) API operations.
 * Blocks are used to organize and categorize prizes in the tombola system.
 */

import apiService from '@shared/services/api/apiService'
import type { Block, BlockFormData, BlockListResponse } from '@shared/types/block'
import {
  BLOCKS_LIST,
  BLOCKS_CREATE,
  BLOCKS_RETRIEVE,
  BLOCKS_UPDATE,
  BLOCKS_DELETE,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

const MAX_PAGE_SIZE = 100 // backend maximum for `per_page`

const blockService = {
  /**
   * Get blocks with pagination, optional search and sort (AT-176).
   * @param {number} [page] - Page number (1-indexed)
   * @param {number} [perPage] - Items per page
   * @param {string} [search] - Search term (block name)
   * @param {number} [_year] - Unused — blocks aren't year-scoped; kept so this matches the
   *   shared EntityListService signature other list services implement.
   * @param {string} [sortBy] - Field to sort by ("name", "start_day", "end_day")
   * @param {'asc' | 'desc'} [sortOrder] - Sort direction
   * @returns {Promise<BlockListResponse>} Response with blocks array, total count, and pagination
   * @example
   * ```typescript
   * const response = await blockService.getAllBlocks(1, 50, 'Woche');
   * console.log(response.blocks); // Array of matching blocks
   * ```
   */
  getAllBlocks: async (
    page: number = 1,
    perPage: number = 50,
    search?: string,
    _year?: number,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc'
  ): Promise<BlockListResponse> => {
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

    const response = await apiService.get<BlockListResponse>(`${BLOCKS_LIST}?${params.toString()}`)
    return unwrapApiResponse<BlockListResponse>(response)
  },

  /**
   * Get every block by walking all pages (blocks are not year-scoped and accumulate).
   * @returns {Promise<Block[]>} All blocks in the backend's default order
   */
  getAllBlocksUnpaged: async (): Promise<Block[]> => {
    const all: Block[] = []
    let totalPages = 1
    for (let page = 1; page <= totalPages; page += 1) {
      const response = await blockService.getAllBlocks(page, MAX_PAGE_SIZE)
      all.push(...(response.blocks || []))
      totalPages = response.total_pages ?? 1
    }
    return all
  },

  /**
   * Get a single block by ID.
   *
   * Retrieves detailed information about a specific block including its item assignments.
   * @param {number} id - The block ID
   * @returns {Promise<Block>} The block object with all associated data
   * @throws {ApiError} If block not found
   * @example
   * ```typescript
   * const block = await blockService.getBlockById(5);
   * console.log(block.name); // Block display name
   * ```
   */
  getBlockById: async (id: number): Promise<Block> => {
    const response = await apiService.get<Block>(BLOCKS_RETRIEVE(id))
    return unwrapApiResponse<Block>(response)
  },

  /**
   * Create a new block.
   *
   * Adds a new category/group for organizing prizes.
   * @param {BlockFormData} data - Block information (name required)
   * @returns {Promise<Block>} The created block with assigned ID
   * @throws {ApiError} If validation fails or name is missing
   * @example
   * ```typescript
   * const newBlock = await blockService.createBlock({
   *   name: 'Electronics',
   *   notes: 'Tech gadgets and electronics'
   * });
   * ```
   */
  createBlock: async (data: BlockFormData): Promise<Block> => {
    const response = await apiService.post<Block>(BLOCKS_CREATE, data)
    return unwrapApiResponse<Block>(response)
  },

  /**
   * Update an existing block.
   *
   * Modifies block information. All fields are optional.
   * @param {number} id - The block ID to update
   * @param {Partial<BlockFormData>} data - Fields to update
   * @returns {Promise<Block>} The updated block object
   * @throws {ApiError} If block not found or validation fails
   * @example
   * ```typescript
   * const updated = await blockService.updateBlock(5, {
   *   notes: 'Updated description'
   * });
   * ```
   */
  updateBlock: async (id: number, data: Partial<BlockFormData>): Promise<Block> => {
    const response = await apiService.put<Block>(BLOCKS_UPDATE(id), data)
    return unwrapApiResponse<Block>(response)
  },

  /**
   * Delete a block.
   *
   * Removes a block from the system. May fail if block has assigned items.
   * @param {number} id - The block ID to delete
   * @returns {Promise<void>}
   * @throws {ApiError} If block not found or has associated items
   * @example
   * ```typescript
   * await blockService.deleteBlock(5);
   * ```
   */
  deleteBlock: async (id: number): Promise<void> => {
    await apiService.delete(BLOCKS_DELETE(id))
  },
}

export default blockService
