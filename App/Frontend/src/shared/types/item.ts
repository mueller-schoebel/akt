/**
 * Item/Prize types for the Adventskalender Tombola frontend.
 *
 * Types for managing prize items donated for the tombola raffle.
 */

import type { Donator } from './donator'
import type { ItemBlockAssignment } from './block'

/**
 * Represents a prize item in the tombola system.
 *
 * Items are the prizes to be raffled off. Each item is donated by a donator,
 * has a monetary value, and can be assigned to blocks and drawn.
 */
export interface Item {
  id: number
  name: string
  quantity: number
  donator_id: number
  donator?: Donator
  raffle_start_day: number
  raffle_end_day: number
  /** All units are drawn together on one day (implicit block); manual block assignments are locked. */
  raffle_as_single_block: boolean
  year: number
  unit_price: number
  notes?: string
  block_assignments: ItemBlockAssignment[]
  total_price: number
  assigned_quantity: number
  available_quantity: number
  created_at: string
  updated_at: string
}

/**
 * Form data for creating or editing an item/prize.
 */
export interface ItemFormData {
  name: string
  quantity: number
  donator_id: number
  raffle_start_day: number
  raffle_end_day: number
  raffle_as_single_block?: boolean
  year?: number
  unit_price: number
  notes?: string
  block_assignments?: Array<{
    block_id: number
    quantity: number
  }>
}

/**
 * Paginated API response containing item list.
 */
export interface ItemListResponse {
  items: Item[]
  total: number
  page: number
  per_page: number
  total_pages: number
  year: number
  [key: string]: Item[] | number
}
