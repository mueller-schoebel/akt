/* eslint-disable jsdoc/require-jsdoc */
import type { TableProps } from 'antd'
import type { SorterResult } from 'antd/es/table/interface'
import type { ColumnsType } from 'antd/es/table'
import type { SortOrder } from '../../EntityList.types'

/** Maps our "asc"/"desc" backend param to antd's "ascend"/"descend" column state, and back. */
const ANTD_TO_BACKEND_ORDER: Record<string, SortOrder> = { ascend: 'asc', descend: 'desc' }
const BACKEND_TO_ANTD_ORDER: Record<SortOrder, 'ascend' | 'descend'> = {
  asc: 'ascend',
  desc: 'descend',
}

export interface UseEntityTableSortParams<TEntity extends { id: number | string }> {
  columns: ColumnsType<TEntity>
  sortBy?: string
  sortOrder?: SortOrder
  setSort: (sortBy?: string, sortOrder?: SortOrder) => void
  setPage: (page: number) => void
}

/**
 * Adapts EntityList's server-driven sort state to antd Table's column
 * `sortOrder` display and `onChange` sort/paginate events (AT-148).
 *
 * `sorter: true` on a column tells antd "sorting happens server-side, don't
 * reorder rows yourself" — antd then reports clicks via `onChange`'s
 * `sorter`/`extra.action` instead of reordering `dataSource` in place. This
 * hook is what turns those events into `setSort` calls, and reflects the
 * current sort back onto the clicked column so its arrow indicator stays in
 * sync after each fetch (antd doesn't track this itself once sorting is
 * delegated to the caller).
 * @param root0 - Hook params.
 * @param root0.columns - The entity's columns (already including the actions column).
 * @param root0.sortBy - Current sort field from `useEntityListData`.
 * @param root0.sortOrder - Current sort direction from `useEntityListData`.
 * @param root0.setSort - Setter from `useEntityListData` to apply a new sort.
 * @param root0.setPage - Setter from `useEntityListData` to change page (paginate action).
 * @returns Columns with `sortOrder` reflected, the Table `onChange` handler, and the raw sort control for non-table UIs.
 */
export function useEntityTableSort<TEntity extends { id: number | string }>({
  columns,
  sortBy,
  sortOrder,
  setSort,
  setPage,
}: UseEntityTableSortParams<TEntity>): {
  columns: ColumnsType<TEntity>
  handleTableChange: TableProps<TEntity>['onChange']
  sortControl: { sortBy?: string; sortOrder?: SortOrder; setSort: typeof setSort }
} {
  const columnsWithSortState = columns.map((col) => ({
    ...col,
    sortOrder:
      'key' in col && col.key === sortBy ? BACKEND_TO_ANTD_ORDER[sortOrder ?? 'asc'] : null,
  }))

  const handleTableChange: TableProps<TEntity>['onChange'] = (
    pagination,
    _filters,
    sorter,
    extra
  ) => {
    if (extra.action === 'sort') {
      const result = Array.isArray(sorter) ? sorter[0] : sorter
      const field = (result as SorterResult<TEntity> | undefined)?.columnKey as
        | string
        | undefined
      const order = (result as SorterResult<TEntity> | undefined)?.order

      setSort(order && field ? field : undefined, order ? ANTD_TO_BACKEND_ORDER[order] : undefined)
    } else if (extra.action === 'paginate' && pagination.current) {
      setPage(pagination.current)
    }
  }

  return {
    columns: columnsWithSortState,
    handleTableChange,
    sortControl: { sortBy, sortOrder, setSort },
  }
}
