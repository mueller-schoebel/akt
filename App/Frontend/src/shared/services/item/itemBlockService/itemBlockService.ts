/**
 * Item Block Assignment API Service module
 *
 * Handles API operations linking items (prizes) to calendar drawing blocks.
 */

import apiService from '@shared/services/api/apiService'
import type { ItemBlockAssignment } from '@shared/types/block'
import { ITEMS_BLOCKS_CREATE, ITEMS_BLOCKS_DELETE } from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

export const itemBlockService = {
  /**
   * Assign an item to a block with specific quantity.
   *
   * Links an item to a block, specifying how many units of the item are in that block.
   * @param {number} itemId - The item ID
   * @param {number} blockId - The block ID
   * @param {number} quantity - Number of units to assign to this block
   * @returns {Promise<ItemBlockAssignment>} The created assignment
   * @throws {ApiError} If item/block not found or quantity invalid
   * @example
   * ```typescript
   * const assignment = await itemBlockService.addBlockAssignment(7, 3, 1);
   * console.log(assignment.id); // Assignment record created
   * ```
   */
  addBlockAssignment: async (
    itemId: number,
    blockId: number,
    quantity: number
  ): Promise<ItemBlockAssignment> => {
    const response = await apiService.post<ItemBlockAssignment>(ITEMS_BLOCKS_CREATE(itemId), {
      block_id: blockId,
      quantity,
    })
    return unwrapApiResponse<ItemBlockAssignment>(response)
  },

  /**
   * Remove a block assignment.
   *
   * Unlinks an item from a block, reducing the available quantity in that block.
   * @param {number} assignmentId - The ItemBlockAssignment ID to remove
   * @returns {Promise<void>}
   * @throws {ApiError} If assignment not found
   * @example
   * ```typescript
   * await itemBlockService.removeBlockAssignment(15);
   * ```
   */
  removeBlockAssignment: async (assignmentId: number): Promise<void> => {
    await apiService.delete(ITEMS_BLOCKS_DELETE(assignmentId))
  },
}

export default itemBlockService
