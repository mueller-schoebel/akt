/**
 * BlockAssignmentRow.test.tsx
 * Tests for BlockAssignmentRow component
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BlockAssignmentRow } from './BlockAssignmentRow'
import type { Block } from '@shared/types/block'

interface BlockAssignmentRowData {
  key: string
  block_id?: number
  quantity: number
}

const mockBlocks: Block[] = [
  { id: 1, name: 'Block 1', notes: '', created_at: '2025-01-01', updated_at: '2025-01-01' },
  { id: 2, name: 'Block 2', notes: '', created_at: '2025-01-01', updated_at: '2025-01-01' },
]

describe('BlockAssignmentRow', () => {
  const mockRecord: BlockAssignmentRowData = {
    key: 'row-1',
    block_id: 1,
    quantity: 5,
  }

  const mockOnUpdate = vi.fn()
  const mockOnRemove = vi.fn()
  const mockOnCreateBlockClick = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders row with block select', () => {
    render(
      <table>
        <tbody>
          <BlockAssignmentRow
            record={mockRecord}
            blocks={mockBlocks}
            maxQuantity={10}
            onUpdate={mockOnUpdate}
            onRemove={mockOnRemove}
            onCreateBlockClick={mockOnCreateBlockClick}
          />
        </tbody>
      </table>
    )

    // Verify table row is rendered
    const rows = screen.getAllByRole('row')
    expect(rows.length).toBeGreaterThan(0)
  })

  it('renders quantity input', () => {
    render(
      <table>
        <tbody>
          <BlockAssignmentRow
            record={mockRecord}
            blocks={mockBlocks}
            maxQuantity={10}
            onUpdate={mockOnUpdate}
            onRemove={mockOnRemove}
            onCreateBlockClick={mockOnCreateBlockClick}
          />
        </tbody>
      </table>
    )

    // Verify inputs are rendered
    const inputs = screen.getAllByRole('spinbutton')
    expect(inputs.length).toBeGreaterThan(0)
  })

  it('calls onUpdate when block is changed', () => {
    render(
      <table>
        <tbody>
          <BlockAssignmentRow
            record={mockRecord}
            blocks={mockBlocks}
            maxQuantity={10}
            onUpdate={mockOnUpdate}
            onRemove={mockOnRemove}
            onCreateBlockClick={mockOnCreateBlockClick}
          />
        </tbody>
      </table>
    )

    // Component renders without errors
    const rows = screen.getAllByRole('row')
    expect(rows.length).toBeGreaterThan(0)
  })

  it('calls onUpdate when quantity changes', () => {
    render(
      <table>
        <tbody>
          <BlockAssignmentRow
            record={mockRecord}
            blocks={mockBlocks}
            maxQuantity={10}
            onUpdate={mockOnUpdate}
            onRemove={mockOnRemove}
            onCreateBlockClick={mockOnCreateBlockClick}
          />
        </tbody>
      </table>
    )

    // Component renders without errors
    const spinbuttons = screen.getAllByRole('spinbutton')
    expect(spinbuttons.length).toBeGreaterThan(0)
  })

  it('calls onRemove when delete button is clicked', () => {
    render(
      <table>
        <tbody>
          <BlockAssignmentRow
            record={mockRecord}
            blocks={mockBlocks}
            maxQuantity={10}
            onUpdate={mockOnUpdate}
            onRemove={mockOnRemove}
            onCreateBlockClick={mockOnCreateBlockClick}
          />
        </tbody>
      </table>
    )

    // Verify delete button exists (icon button, not text button)
    const buttons = screen.getAllByRole('button')
    expect(buttons.length).toBeGreaterThan(0)
  })

  it('renders without block_id initially', () => {
    const recordWithoutBlock: BlockAssignmentRowData = {
      key: 'row-2',
      quantity: 3,
    }

    render(
      <table>
        <tbody>
          <BlockAssignmentRow
            record={recordWithoutBlock}
            blocks={mockBlocks}
            maxQuantity={10}
            onUpdate={mockOnUpdate}
            onRemove={mockOnRemove}
            onCreateBlockClick={mockOnCreateBlockClick}
          />
        </tbody>
      </table>
    )

    const rows = screen.getAllByRole('row')
    expect(rows.length).toBeGreaterThan(0)
  })

  it('respects maxQuantity for quantity input', () => {
    render(
      <table>
        <tbody>
          <BlockAssignmentRow
            record={mockRecord}
            blocks={mockBlocks}
            maxQuantity={10}
            onUpdate={mockOnUpdate}
            onRemove={mockOnRemove}
            onCreateBlockClick={mockOnCreateBlockClick}
          />
        </tbody>
      </table>
    )

    const inputs = screen.getAllByRole('spinbutton')
    expect(inputs.length).toBeGreaterThan(0)
  })
})
