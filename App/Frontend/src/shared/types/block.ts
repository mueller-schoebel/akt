/**
 * Block/category types for the Adventskalender Tombola frontend.
 *
 * A block represents a category or group used to organize items in the tombola.
 * Items can be assigned to blocks with specific quantities.
 */

/**
 * Represents a block (category) in the tombola system.
 *
 * Blocks are used to organize and categorize prizes for the draw.
 */
export interface Block {
  id: number
  name: string
  start_day: number
  end_day: number
  notes?: string
  created_at: string
  updated_at: string
  item_assignments?: ItemBlockAssignment[]
}

/**
 * Links an item to a block with a specific quantity.
 *
 * Represents many-to-many relationship between items and blocks.
 */
export interface ItemBlockAssignment {
  id: number
  item_id: number
  block_id: number
  block_name?: string
  quantity: number
  created_at: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  item?: any
}

/**
 * Form data for creating or editing a block.
 */
export interface BlockFormData {
  name: string
  start_day: number
  end_day: number
  notes?: string
}

/**
 * API response containing a list of blocks.
 */
export interface BlockListResponse {
  blocks: Block[]
  total: number
  page: number
  per_page: number
  total_pages: number
  [key: string]: Block[] | number
}
