/* eslint-disable jsdoc/require-jsdoc */
import { useState, useEffect, useCallback, useRef } from 'react'
import { App } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useUrlState } from '@shared/hooks/useUrlState'
import { translateApiError } from '@shared/utils'
import { oneOf } from '@shared/utils/urlState'
import type { EntityListService, SortOrder } from '../../EntityList.types'

export interface UseEntityListDataParams<TEntity extends { id: number | string }> {
  service: EntityListService<TEntity>
  defaultPageSize: number
  shareSearch: boolean
  columns: ColumnsType<TEntity>
  useYearFilter: boolean
  currentYear?: number
  entitiesKey: string
  urlKey: string
  entityNamePlural: string
  onLoadComplete?: () => void
  refreshKey?: unknown
  t: (key: string, options?: Record<string, string>) => string
}

/**
 * Validates a page parameter.
 * @param raw - Raw query value.
 * @returns A positive page number, or `null`.
 */
const parsePage = (raw: string): number | null => (/^[1-9]\d{0,5}$/.test(raw) ? Number(raw) : null)

export function useEntityListData<TEntity extends { id: number | string }>({
  service,
  defaultPageSize,
  shareSearch,
  columns,
  useYearFilter,
  currentYear,
  entitiesKey,
  urlKey,
  entityNamePlural,
  onLoadComplete,
  refreshKey,
  t,
}: UseEntityListDataParams<TEntity>) {
  const { message } = App.useApp()
  const [entities, setEntities] = useState<TEntity[]>([])
  const [total, setTotal] = useState(0)
  const [searchText, setSearchText] = useUrlState<string>(
    shareSearch ? `${urlKey}.q` : null,
    '',
    (raw) => raw
  )
  // Search, page and sorting live in the address (#181). The page of an unshared search is left
  // out: without the term it would point somewhere else for the recipient.
  const [page, setPage] = useUrlState(`${urlKey}.page`, 1, parsePage, {
    hidden: !!searchText && !shareSearch,
  })
  const [loading, setLoading] = useState(false)
  const [sortByValue, setSortBy] = useUrlState<string>(`${urlKey}.sort`, '', (raw) =>
    columns.some((c) => c.sorter && c.key === raw) ? raw : null
  )
  const [sortOrderValue, setSortOrder] = useUrlState<SortOrder | ''>(
    `${urlKey}.order`,
    '',
    oneOf<SortOrder>('asc', 'desc'),
    { hidden: !sortByValue }
  )
  const sortBy = sortByValue || undefined
  const sortOrder = (sortBy && sortOrderValue) || undefined

  // message/t/service have no bearing on *when* a fetch should happen — only
  // on how a result is reported once it lands, or how it's fetched. Reading
  // them via a ref (kept fresh every render) instead of closing over them
  // directly keeps loadEntities' identity — and the effect below that calls
  // it on mount/query-change — stable even if any of them happens to change
  // between renders, instead of re-fetching on every render (AT-199).
  // service specifically matters because several callers (e.g. CustomerList,
  // DonatorList) pass `service={{ getAll: ..., delete: ... }}` as a fresh
  // object literal on every render — without this, loadEntities' identity
  // would change (and thus refetch) on every one of those callers' renders,
  // reintroducing the exact loop this hook exists to prevent.
  const messageRef = useRef(message)
  messageRef.current = message
  const tRef = useRef(t)
  tRef.current = t
  const serviceRef = useRef(service)
  serviceRef.current = service

  const loadEntities = useCallback(
    async function () {
      setLoading(true)
      try {
        const response = await serviceRef.current.getAll(
          page,
          defaultPageSize,
          searchText || undefined,
          useYearFilter ? currentYear : undefined,
          sortBy,
          sortOrder
        )
        if (response && response[entitiesKey]) {
          const rows = response[entitiesKey] as TEntity[]
          setEntities(rows)
          setTotal(response.total || 0)
          // A linked or remembered page can lie past the end of the list: show the last one.
          if (rows.length === 0 && response.total > 0 && page > 1) {
            setPage(Math.ceil(response.total / defaultPageSize))
          }
        } else {
          messageRef.current.error(tRef.current('entity_list.invalid_response'))
          setEntities([])
          setTotal(0)
        }
      } catch (error: unknown) {
        const errorMessage = translateApiError(
          error,
          tRef.current('entity_list.load_failed', { entity: entityNamePlural })
        )
        messageRef.current.error(errorMessage)
        setEntities([])
        setTotal(0)
      } finally {
        setLoading(false)
      }
    },
    [
      page,
      defaultPageSize,
      searchText,
      currentYear,
      useYearFilter,
      sortBy,
      sortOrder,
      entitiesKey,
      entityNamePlural,
      setPage,
    ]
  )

  useEffect(
    function () {
      loadEntities()
    },
    [loadEntities]
  )

  // Reload when the caller signals its data changed. Compared against the
  // last seen value (not a "first run" flag) so StrictMode's effect replay
  // and loadEntities' own identity changes don't trigger an extra fetch.
  const lastRefreshKeyRef = useRef(refreshKey)
  useEffect(
    function () {
      if (lastRefreshKeyRef.current === refreshKey) return
      lastRefreshKeyRef.current = refreshKey
      loadEntities()
    },
    [refreshKey, loadEntities]
  )

  useEffect(
    function () {
      if (!loading && onLoadComplete) onLoadComplete()
    },
    [loading, onLoadComplete]
  )

  const setSort = useCallback(
    function (newSortBy?: string, newSortOrder?: SortOrder) {
      setSortBy(newSortBy ?? '')
      setSortOrder(newSortOrder ?? '')
      setPage(1)
    },
    [setSortBy, setSortOrder, setPage]
  )

  return {
    searchText,
    setSearchText,
    entities,
    total,
    page,
    setPage,
    loading,
    loadEntities,
    sortBy,
    sortOrder,
    setSort,
  }
}
