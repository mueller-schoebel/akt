import { Button, Select, Space } from 'antd'
import { SortAscendingOutlined, SortDescendingOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import type { TFunction } from 'i18next'
import type { SortOrder } from '../EntityList.types'
import { HelpTooltip } from '@components/HelpTooltip'

/**
 * Sort state and setter, as produced by `useEntityTableSort`.
 */
export interface EntityCardSortControl {
  /** Current sort field (a column key), if any */
  sortBy?: string
  /** Current sort direction */
  sortOrder?: SortOrder
  /** Applies a new sort; called with no arguments to clear it */
  setSort: (sortBy?: string, sortOrder?: SortOrder) => void
}

/**
 * Props for the EntityCardSortSelect component
 */
export interface EntityCardSortSelectProps<TEntity extends { id: number | string }> {
  /** The table columns; those with `sorter` and a string title become sort options */
  columns: ColumnsType<TEntity>
  /** Current sort state and setter */
  sortControl: EntityCardSortControl
  /** Translation function */
  t: TFunction
}

/**
 * EntityCardSortSelect - Mobile counterpart to the table's sortable column headers:
 * a field select plus a direction toggle that drive the same server-side sort.
 * Renders nothing when no column is sortable.
 * @param props - Component props
 * @param props.columns - The table columns; those with `sorter` and a string title become sort options
 * @param props.sortControl - Current sort state and setter
 * @param props.t - Translation function
 * @returns The sort controls, or null when nothing is sortable
 */
export function EntityCardSortSelect<TEntity extends { id: number | string }>({
  columns,
  sortControl,
  t,
}: EntityCardSortSelectProps<TEntity>) {
  const { sortBy, sortOrder, setSort } = sortControl
  const options = columns.flatMap((col) =>
    col.sorter && 'key' in col && typeof col.key === 'string' && typeof col.title === 'string'
      ? [{ value: col.key, label: col.title }]
      : []
  )

  if (options.length === 0) {
    return null
  }

  const isDescending = sortOrder === 'desc'
  const directionLabel = isDescending
    ? t('entity_list.sort_descending')
    : t('entity_list.sort_ascending')

  return (
    <Space.Compact style={{ width: '100%', marginBottom: 12 }}>
      <Select
        allowClear
        style={{ flex: 1 }}
        placeholder={t('entity_list.sort_by')}
        aria-label={t('entity_list.sort_by')}
        value={sortBy}
        options={options}
        onChange={(field?: string) => setSort(field, field ? (sortOrder ?? 'asc') : undefined)}
      />
      <HelpTooltip text={directionLabel}>
        <Button
          icon={isDescending ? <SortDescendingOutlined /> : <SortAscendingOutlined />}
          disabled={!sortBy}
          aria-label={directionLabel}
          onClick={() => setSort(sortBy, isDescending ? 'asc' : 'desc')}
        />
      </HelpTooltip>
    </Space.Compact>
  )
}

export default EntityCardSortSelect
