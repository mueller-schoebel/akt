/* eslint-disable jsdoc/require-jsdoc -- small inline handlers, same pattern as useItemForm. */
import { useState } from 'react'

export interface BlockAssignmentRow {
  key: string
  block_id?: number
  quantity: number
}

/**
 * Local state and handlers for the editable block-assignment rows of ItemForm.
 * @returns The rows plus add/remove/change handlers and the assigned total.
 */
export function useBlockAssignmentRows() {
  const [blockAssignments, setBlockAssignments] = useState<BlockAssignmentRow[]>([])

  const getTotalAssignedQuantity = () =>
    blockAssignments.reduce((sum, a) => sum + (a.quantity || 0), 0)
  const handleAddBlockAssignment = () =>
    setBlockAssignments([...blockAssignments, { key: Date.now().toString(), quantity: 1 }])
  const handleRemoveBlockAssignment = (key: string) =>
    setBlockAssignments(blockAssignments.filter((a) => a.key !== key))
  const handleBlockAssignmentChange = (
    key: string,
    field: 'block_id' | 'quantity',
    val: number | undefined
  ) => {
    setBlockAssignments(blockAssignments.map((a) => (a.key === key ? { ...a, [field]: val } : a)))
  }

  return {
    blockAssignments,
    setBlockAssignments,
    getTotalAssignedQuantity,
    handleAddBlockAssignment,
    handleRemoveBlockAssignment,
    handleBlockAssignmentChange,
  }
}
