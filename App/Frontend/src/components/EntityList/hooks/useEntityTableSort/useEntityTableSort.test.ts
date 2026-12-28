import { describe, it, expect, vi } from 'vitest'
import { renderHook } from '@testing-library/react'
import type { ColumnsType } from 'antd/es/table'
import type { TableProps } from 'antd'
import { useEntityTableSort } from './useEntityTableSort'

interface Row {
  id: number
  name: string
}

const columns: ColumnsType<Row> = [
  { title: 'Name', key: 'name', dataIndex: 'name', sorter: true },
  { title: 'Other', key: 'other', dataIndex: 'other' },
]

describe('useEntityTableSort', () => {
  it('reflects the active sort onto the matching column, leaves others unset', () => {
    const { result } = renderHook(() =>
      useEntityTableSort({ columns, sortBy: 'name', sortOrder: 'desc', setSort: vi.fn(), setPage: vi.fn() })
    )

    expect(result.current.columns.find((c) => c.key === 'name')?.sortOrder).toBe('descend')
    expect(result.current.columns.find((c) => c.key === 'other')?.sortOrder).toBeNull()
  })

  it('calls setSort with the backend-style order on a sort change', () => {
    const setSort = vi.fn()
    const { result } = renderHook(() =>
      useEntityTableSort({ columns, sortBy: undefined, sortOrder: undefined, setSort, setPage: vi.fn() })
    )

    result.current.handleTableChange?.(
      { current: 1 },
      {},
      { columnKey: 'name', order: 'descend' },
      { action: 'sort' } as Parameters<NonNullable<TableProps<Row>['onChange']>>[3]
    )

    expect(setSort).toHaveBeenCalledWith('name', 'desc')
  })

  it('clears the sort when the column sort indicator is removed', () => {
    const setSort = vi.fn()
    const { result } = renderHook(() =>
      useEntityTableSort({ columns, sortBy: 'name', sortOrder: 'asc', setSort, setPage: vi.fn() })
    )

    result.current.handleTableChange?.(
      { current: 1 },
      {},
      { columnKey: 'name', order: undefined },
      { action: 'sort' } as Parameters<NonNullable<TableProps<Row>['onChange']>>[3]
    )

    expect(setSort).toHaveBeenCalledWith(undefined, undefined)
  })

  it('does not touch sort state on a plain pagination change', () => {
    const setSort = vi.fn()
    const setPage = vi.fn()
    const { result } = renderHook(() =>
      useEntityTableSort({ columns, sortBy: 'name', sortOrder: 'asc', setSort, setPage })
    )

    result.current.handleTableChange?.(
      { current: 3 },
      {},
      {},
      { action: 'paginate' } as Parameters<NonNullable<TableProps<Row>['onChange']>>[3]
    )

    expect(setPage).toHaveBeenCalledWith(3)
    expect(setSort).not.toHaveBeenCalled()
  })
})
