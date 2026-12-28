/* eslint-disable jsdoc/require-jsdoc */
import { useState, useEffect, useCallback, useRef } from 'react'
import { App } from 'antd'
import { translateApiError } from '@shared/utils'
import type { EntityListService, SortOrder } from '../../EntityList.types'

export interface UseEntityListDataParams<TEntity extends { id: number | string }> {
  service: EntityListService<TEntity>
  defaultPageSize: number
  searchText: string
  useYearFilter: boolean
  currentYear?: number
  entitiesKey: string
  entityNamePlural: string
  onLoadComplete?: () => void
  refreshKey?: unknown
  t: (key: string, options?: Record<string, string>) => string
}

export function useEntityListData<TEntity extends { id: number | string }>({
  service,
  defaultPageSize,
  searchText,
  useYearFilter,
  currentYear,
  entitiesKey,
  entityNamePlural,
  onLoadComplete,
  refreshKey,
  t,
}: UseEntityListDataParams<TEntity>) {
  const { message } = App.useApp()
  const [entities, setEntities] = useState<TEntity[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(false)
  const [sortBy, setSortBy] = useState<string | undefined>(undefined)
  const [sortOrder, setSortOrder] = useState<SortOrder | undefined>(undefined)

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
          setEntities(response[entitiesKey] as TEntity[])
          setTotal(response.total || 0)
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

  const setSort = useCallback(function (newSortBy?: string, newSortOrder?: SortOrder) {
    setSortBy(newSortBy)
    setSortOrder(newSortOrder)
    setPage(1)
  }, [])

  return {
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
