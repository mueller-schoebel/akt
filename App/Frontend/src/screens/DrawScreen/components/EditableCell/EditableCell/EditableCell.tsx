/**
 * EditableCell Component - Smart container for inline editing of draw assignment fields
 *
 * Manages the edit state and delegates rendering to specialized cell components
 * based on the field type (status, delivery_method, notes, or default)
 */

import { useState } from 'react'
import type { DrawAssignment } from '@shared/types/draw'
import { StatusCell } from '../StatusCell'
import { DeliveryMethodCell } from '../DeliveryMethodCell'
import { NotesCell } from '../NotesCell'

interface EditableCellProps {
  /**
   * Current cell value
   */
  value: string | null | undefined
  /**
   * The draw assignment record being edited
   */
  record: DrawAssignment
  /**
   * The field name being edited
   */
  field: keyof DrawAssignment
  /**
   * Async callback to handle save operations; omit it to render the value
   * read-only (read-only draws permission, AT-353)
   */
  onUpdate?: (record: DrawAssignment, field: keyof DrawAssignment, value: string) => Promise<void>
  /**
   * Optional options for delivery method select
   */
  options?: string[]
}

/**
 * EditableCell - Smart container that manages state and dispatches to cell-specific components
 *
 * Maps field types to appropriate cell renderers:
 * - 'status' → StatusCell
 * - 'delivery_method' → DeliveryMethodCell
 * - 'notes' → NotesCell
 * - other → plain text rendering
 * @param root0 - Component props
 * @param root0.value - Current cell value
 * @param root0.record - The draw assignment record being edited
 * @param root0.field - The field name being edited
 * @param root0.onUpdate - Async callback to handle save operations; omitted means read-only
 * @param root0.options - Optional options for delivery method select
 * @returns React element rendering the appropriate cell type
 */
export function EditableCell({ value, record, field, onUpdate, options }: EditableCellProps) {
  const [saving, setSaving] = useState(false)

  /**
   * Handles saving changes to the assignment field
   * @param newValue - The new value to save
   * @returns Promise that resolves when save operation completes
   */
  const handleSave = async (newValue: string) => {
    if (!onUpdate) return
    setSaving(true)
    try {
      await onUpdate(record, field, newValue)
    } catch (error) {
      console.error('Error saving:', error)
    } finally {
      setSaving(false)
    }
  }

  // Status select
  if (field === 'status') {
    return <StatusCell value={value} onSave={handleSave} isLoading={saving} readOnly={!onUpdate} />
  }

  if (!onUpdate) {
    return <span>{value || '-'}</span>
  }

  // Delivery method with custom options
  if (field === 'delivery_method' && options) {
    return (
      <DeliveryMethodCell value={value} options={options} onSave={handleSave} isLoading={saving} />
    )
  }

  // Notes textarea with click-to-edit
  if (field === 'notes') {
    return <NotesCell value={value} onSave={handleSave} isLoading={saving} />
  }

  // Default: plain text
  return <span>{value}</span>
}
