/* eslint-disable jsdoc/require-jsdoc -- small inline handlers, same pattern as useItemForm. */
import { useState } from 'react'

export interface BlockAssignmentRow {
  key: string
  block_id?: number
  quantity: number
}

/**
 * Local state and handlers for the editable block-assignment rows of ItemForm.
 * @returns The rows plus add/remove/change handlers and the row a new block is created for.
 */
export function useBlockAssignmentRows() {
  const [blockAssignments, setBlockAssignments] = useState<BlockAssignmentRow[]>([])
  // Row whose "create new block" was clicked; the modal is open while it is set.
  const [blockCreationRowKey, setBlockCreationRowKey] = useState<string | null>(null)

  const handleAddBlockAssignment = () =>
    setBlockAssignments((rows) => [...rows, { key: Date.now().toString(), quantity: 1 }])
  const handleRemoveBlockAssignment = (key: string) =>
    setBlockAssignments((rows) => rows.filter((a) => a.key !== key))
  const handleBlockAssignmentChange = (
    key: string,
    field: 'block_id' | 'quantity',
    val: number | undefined
  ) => {
    setBlockAssignments((rows) => rows.map((a) => (a.key === key ? { ...a, [field]: val } : a)))
  }

  return {
    blockAssignments,
    setBlockAssignments,
    blockCreationRowKey,
    setBlockCreationRowKey,
    handleAddBlockAssignment,
    handleRemoveBlockAssignment,
    handleBlockAssignmentChange,
  }
}
