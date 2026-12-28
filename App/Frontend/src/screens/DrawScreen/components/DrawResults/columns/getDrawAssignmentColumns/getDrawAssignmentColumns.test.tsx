/**
 * getDrawAssignmentColumns.test.tsx
 * Tests for draw assignment table columns configuration
 */

import { describe, it, expect, vi } from 'vitest'
import type { DrawAssignment } from '@shared/types/draw'
import i18n from '@shared/i18n/i18n'
import { getDrawAssignmentColumns } from './getDrawAssignmentColumns'

const mockAssignment: DrawAssignment = {
  id: 1,
  item_id: 1,
  item_name: 'Test Item',
  item_value: 50,
  customer_id: 1,
  customer_name: 'John Doe',
  customer_address: '123 Main St',
  day: 1,
  winning_number: 1001,
  status: 'offen',
  delivery_method: 'Versand',
  notes: 'Test notes',
  block_id: null,
  pending_change_request: null,
  address_snapshot: null,
}

describe('getDrawAssignmentColumns', () => {
  it('returns array of column definitions', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    expect(Array.isArray(columns)).toBe(true)
    expect(columns.length).toBeGreaterThan(0)
  })

  it('includes day column', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const dayColumn = columns.find((col) => col.key === 'day')
    expect(dayColumn).toBeDefined()
    expect(dayColumn?.title).toBe('Tag')
  })

  it('includes item name column', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const itemColumn = columns.find((col) => col.key === 'item_name')
    expect(itemColumn).toBeDefined()
    expect(itemColumn?.title).toBe('Preis')
  })

  it('includes status column', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const statusColumn = columns.find((col) => col.key === 'status')
    expect(statusColumn).toBeDefined()
    expect(statusColumn?.title).toBe('Status')
  })

  it('includes delivery method column', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const deliveryColumn = columns.find((col) => col.key === 'delivery_method')
    expect(deliveryColumn).toBeDefined()
    expect(deliveryColumn?.title).toBe('Versandart')
  })

  it('includes notes column', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const notesColumn = columns.find((col) => col.key === 'notes')
    expect(notesColumn).toBeDefined()
    expect(notesColumn?.title).toBe('Notizen')
  })

  it('includes block column', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const blockColumn = columns.find((col) => col.key === 'block_id')
    expect(blockColumn).toBeDefined()
    expect(blockColumn?.title).toBe('Block')
  })

  it('sorts the address column alphabetically, treating null as empty', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)
    const addressColumn = columns.find((col) => col.key === 'customer_address')
    expect(addressColumn?.sorter).toBeDefined()

    const sorter = addressColumn!.sorter as (a: DrawAssignment, b: DrawAssignment) => number
    const a = { ...mockAssignment, customer_address: 'Am Bach 1' }
    const b = { ...mockAssignment, customer_address: 'Zeppelinstr. 9' }
    expect(sorter(a, b)).toBeLessThan(0)
    expect(sorter({ ...a, customer_address: null }, b)).toBeLessThan(0)
  })

  it('sorts the delivery method column alphabetically and filters by known methods', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Abholung', 'Versand'], 'EUR', i18n.t)
    const deliveryColumn = columns.find((col) => col.key === 'delivery_method')
    expect(deliveryColumn?.sorter).toBeDefined()
    expect(deliveryColumn?.filters).toEqual([
      { text: 'Abholung', value: 'Abholung' },
      { text: 'Versand', value: 'Versand' },
    ])

    const sorter = deliveryColumn!.sorter as (a: DrawAssignment, b: DrawAssignment) => number
    const a = { ...mockAssignment, delivery_method: 'Abholung' }
    const b = { ...mockAssignment, delivery_method: 'Versand' }
    expect(sorter(a, b)).toBeLessThan(0)

    const onFilter = deliveryColumn!.onFilter as (value: string, record: DrawAssignment) => boolean
    expect(onFilter('Versand', b)).toBe(true)
    expect(onFilter('Abholung', b)).toBe(false)
  })

  it('sorts the notes column alphabetically, treating null as empty', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)
    const notesColumn = columns.find((col) => col.key === 'notes')
    expect(notesColumn?.sorter).toBeDefined()

    const sorter = notesColumn!.sorter as (a: DrawAssignment, b: DrawAssignment) => number
    const a = { ...mockAssignment, notes: 'aaa' }
    const b = { ...mockAssignment, notes: 'zzz' }
    expect(sorter(a, b)).toBeLessThan(0)
    expect(sorter({ ...a, notes: null }, b)).toBeLessThan(0)
  })

  it('sorts the block column numerically, treating null as 0', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)
    const blockColumn = columns.find((col) => col.key === 'block_id')
    expect(blockColumn?.sorter).toBeDefined()

    const sorter = blockColumn!.sorter as (a: DrawAssignment, b: DrawAssignment) => number
    const a = { ...mockAssignment, block_id: 1 }
    const b = { ...mockAssignment, block_id: 9 }
    expect(sorter(a, b)).toBeLessThan(0)
    expect(sorter({ ...a, block_id: null }, b)).toBeLessThan(0)
  })

  it('renders day with icon and format', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const dayColumn = columns.find((col) => col.key === 'day')
    expect(dayColumn?.render).toBeDefined()

    if (dayColumn?.render && typeof dayColumn.render !== 'boolean') {
      const result = dayColumn.render(1, mockAssignment, 0)
      expect(result).toBeDefined()
    }
  })

  it('formats item value as currency', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const valueColumn = columns.find((col) => col.key === 'item_value')
    if (valueColumn?.render && typeof valueColumn.render !== 'boolean') {
      const result = valueColumn.render(50, mockAssignment, 0)
      expect(result).toContain('50,00')
      expect(result).toContain('€')
    }
  })

  it('formats item_value using the given currency', () => {
    const columns = getDrawAssignmentColumns(vi.fn(), [], 'USD', i18n.t)
    const valueColumn = columns.find((c) => c.key === 'item_value')
    expect(valueColumn?.render?.(12.5, {} as DrawAssignment, 0)).toContain('$')
  })

  it('includes all required columns', () => {
    const mockHandler = vi.fn()
    const columns = getDrawAssignmentColumns(mockHandler, ['Versand'], 'EUR', i18n.t)

    const columnKeys = columns.map((col) => col.key)
    expect(columnKeys).toContain('day')
    expect(columnKeys).toContain('item_name')
    expect(columnKeys).toContain('item_value')
    expect(columnKeys).toContain('winning_number')
    expect(columnKeys).toContain('customer_name')
    expect(columnKeys).toContain('customer_address')
    expect(columnKeys).toContain('status')
    expect(columnKeys).toContain('delivery_method')
    expect(columnKeys).toContain('notes')
    expect(columnKeys).toContain('block_id')
  })
})
