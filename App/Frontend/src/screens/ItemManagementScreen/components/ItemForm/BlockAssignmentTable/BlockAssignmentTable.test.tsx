/**
 * BlockAssignmentTable.test.tsx
 * Tests for BlockAssignmentTable component
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { BlockAssignmentTable } from './BlockAssignmentTable'
import type { Block } from '@shared/types/block'
import { theme } from '@shared/styles'
import userEvent from '@testing-library/user-event'
import i18n from '@shared/i18n/i18n'

/**
 * Hovers an element and waits until a tooltip with the given text is shown.
 * @param el - Element to hover.
 * @param text - Expected tooltip text.
 */
async function expectHelpOnHover(el: HTMLElement, text: string) {
  await userEvent.hover(el)
  await waitFor(() =>
    expect(screen.getAllByRole('tooltip').some((tip) => tip.textContent?.includes(text))).toBe(true)
  )
}

interface BlockAssignmentRowData {
  key: string
  block_id?: number
  quantity: number
}

const mockBlocks: Block[] = [
  { id: 1, name: 'Block 1', notes: '', created_at: '2025-01-01', updated_at: '2025-01-01' },
  { id: 2, name: 'Block 2', notes: '', created_at: '2025-01-01', updated_at: '2025-01-01' },
]

describe('BlockAssignmentTable', () => {
  const mockAssignments: BlockAssignmentRowData[] = [
    { key: 'row-1', block_id: 1, quantity: 3 },
    { key: 'row-2', block_id: 2, quantity: 2 },
  ]

  const mockOnAdd = vi.fn()
  const mockOnUpdate = vi.fn()
  const mockOnRemove = vi.fn()
  const mockOnCreateBlockClick = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('names the block and quantity field of every row', () => {
    render(
      <BlockAssignmentTable
        assignments={mockAssignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    for (const row of [1, 2]) {
      expect(screen.getByRole('combobox', { name: `Block, Zeile ${row}` })).toBeInTheDocument()
      expect(screen.getByRole('spinbutton', { name: `Anzahl, Zeile ${row}` })).toBeInTheDocument()
    }
  })

  it('renders table with assignments', () => {
    render(
      <BlockAssignmentTable
        assignments={mockAssignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    // Using getByRole (not getByText) because `scroll={{ x: 'max-content' }}` (added in
    // AT-214) makes Ant Design render an extra hidden measurement row that
    // duplicates each column title as plain text outside the table structure.
    // Only the real header cells carry the `columnheader` role.
    expect(screen.getByRole('columnheader', { name: 'Block' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'Anzahl' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'Aktionen' })).toBeInTheDocument()
  })

  it('displays quantity summary', () => {
    render(
      <BlockAssignmentTable
        assignments={mockAssignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    expect(screen.getByText(/Gesamt: 10/)).toBeInTheDocument()
    expect(screen.getByText(/Zugeordnet: 5/)).toBeInTheDocument()
    expect(screen.getByText(/Verfügbar: 5/)).toBeInTheDocument()
  })

  it('shows warning when total assigned exceeds max', () => {
    const assignments: BlockAssignmentRowData[] = [
      { key: 'row-1', block_id: 1, quantity: 8 },
      { key: 'row-2', block_id: 2, quantity: 5 },
    ]

    render(
      <BlockAssignmentTable
        assignments={assignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    expect(screen.getByText(/Zuordnungen überschreiten Preis-Anzahl!/)).toBeInTheDocument()
  })

  it('calls onAdd when add button is clicked', () => {
    render(
      <BlockAssignmentTable
        assignments={mockAssignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    const addButton = screen.getByText('Block-Zuordnung hinzufügen')
    fireEvent.click(addButton)
    expect(mockOnAdd).toHaveBeenCalled()
  })

  it('renders empty state message when no blocks', () => {
    render(
      <BlockAssignmentTable
        assignments={[]}
        blocks={[]}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    expect(screen.getByText(/Keine Blöcke vorhanden/)).toBeInTheDocument()
  })

  it('renders no assignments message when table is empty', () => {
    render(
      <BlockAssignmentTable
        assignments={[]}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    expect(screen.getByText('Keine Block-Zuordnungen')).toBeInTheDocument()
  })

  it('calculates available quantity correctly', () => {
    const assignments: BlockAssignmentRowData[] = [
      { key: 'row-1', block_id: 1, quantity: 3 },
      { key: 'row-2', block_id: 2, quantity: 2 },
    ]

    render(
      <BlockAssignmentTable
        assignments={assignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    expect(screen.getByText(/Verfügbar: 5/)).toBeInTheDocument()
  })

  it('shows green available quantity when positive', () => {
    render(
      <BlockAssignmentTable
        assignments={mockAssignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    const availableText = screen.getByText(/Verfügbar: 5/)
    // Check for green color
    expect(availableText).toHaveStyle({ color: theme.colors.statusSuccess })
  })

  it('shows red available quantity when negative', () => {
    const assignments: BlockAssignmentRowData[] = [
      { key: 'row-1', block_id: 1, quantity: 8 },
      { key: 'row-2', block_id: 2, quantity: 5 },
    ]

    render(
      <BlockAssignmentTable
        assignments={assignments}
        blocks={mockBlocks}
        maxQuantity={10}
        onAdd={mockOnAdd}
        onUpdate={mockOnUpdate}
        onRemove={mockOnRemove}
        onCreateBlockClick={mockOnCreateBlockClick}
      />
    )

    const availableText = screen.getByText(/Verfügbar: -3/)
    // Check for red color
    expect(availableText).toHaveStyle({ color: theme.colors.statusError })
  })
})

describe('BlockAssignmentTable help tooltips', () => {
  const props = {
    assignments: [{ key: 'row-1', block_id: 1, quantity: 3 }],
    blocks: mockBlocks,
    maxQuantity: 10,
    onAdd: vi.fn(),
    onUpdate: vi.fn(),
    onRemove: vi.fn(),
    onCreateBlockClick: vi.fn(),
  }

  it('labels the icon-only remove button and explains it on hover', async () => {
    render(<BlockAssignmentTable {...props} />)
    const remove = screen.getByRole('button', { name: i18n.t('help.items.removeBlockAssignment') })
    await expectHelpOnHover(remove, i18n.t('help.items.removeBlockAssignment'))
  })

  it('removes the row once the confirmation is accepted', async () => {
    render(<BlockAssignmentTable {...props} />)
    fireEvent.click(
      screen.getByRole('button', { name: i18n.t('help.items.removeBlockAssignment') })
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Ja' }))
    await waitFor(() => expect(props.onRemove).toHaveBeenCalledWith('row-1'))
  })

  it('explains block assignments via an info icon', async () => {
    render(<BlockAssignmentTable {...props} />)
    await expectHelpOnHover(
      screen.getByRole('button', { name: 'Hilfe' }),
      i18n.t('help.items.blockAssignments')
    )
  })
})
