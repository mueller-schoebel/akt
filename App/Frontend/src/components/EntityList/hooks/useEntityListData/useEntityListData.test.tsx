import { describe, it, expect, vi } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { App } from 'antd'
import type { ReactNode } from 'react'
import { useEntityListData } from './useEntityListData'
import type { EntityListService } from '../../EntityList.types'

interface FakeEntity {
  id: number
  name: string
}

const wrapper = ({ children }: { children: ReactNode }) => <App>{children}</App>

describe('useEntityListData', () => {
  it('does not refetch when the hook consumer re-renders with new message/t references', async () => {
    // Regression test for AT-199: loadEntities used to close over `message`
    // (from App.useApp()) and `t` directly in its useCallback deps, so a
    // fresh reference on either — which the consumer's own re-render can
    // produce even though neither affects *what* to fetch — retriggered the
    // effect that calls loadEntities, causing a continuous refetch loop.
    const getAll = vi.fn<EntityListService<FakeEntity>['getAll']>().mockResolvedValue({
      entities: [{ id: 1, name: 'Test' }],
      total: 1,
      page: 1,
      per_page: 20,
      total_pages: 1,
    })
    const service: EntityListService<FakeEntity> = { getAll, delete: vi.fn() }

    const { rerender } = renderHook(
      (props: { t: (key: string, options?: Record<string, string>) => string }) =>
        useEntityListData<FakeEntity>({
          service,
          defaultPageSize: 20,
          searchText: '',
          useYearFilter: false,
          entitiesKey: 'entities',
          entityNamePlural: 'Entities',
          t: props.t,
        }),
      { wrapper, initialProps: { t: (key: string) => key } }
    )

    await waitFor(() => expect(getAll).toHaveBeenCalledTimes(1))

    // A brand-new `t` function identity on every re-render, same as an
    // unstable translation-function reference would produce.
    for (let i = 0; i < 5; i++) {
      rerender({ t: (key: string) => key })
    }

    // Give any (bugged) extra effect runs a chance to fire before asserting.
    await new Promise((resolve) => setTimeout(resolve, 50))

    expect(getAll).toHaveBeenCalledTimes(1)
  })

  it('does not refetch when the consumer passes a fresh service object literal on every render', async () => {
    // Regression test for a gap found in review: CustomerList/DonatorList
    // pass `service={{ getAll: ..., delete: ... }}` as a fresh object
    // literal on every render (not a stable module-level export like most
    // other EntityList consumers), so `service` itself needed the same
    // ref-based treatment as message/t — otherwise those two screens would
    // still refetch continuously despite the message/t fix.
    const getAll = vi.fn<EntityListService<FakeEntity>['getAll']>().mockResolvedValue({
      entities: [{ id: 1, name: 'Test' }],
      total: 1,
      page: 1,
      per_page: 20,
      total_pages: 1,
    })

    const { rerender } = renderHook(
      () =>
        useEntityListData<FakeEntity>({
          // A fresh object literal every render, like CustomerList/DonatorList.
          service: { getAll, delete: vi.fn() },
          defaultPageSize: 20,
          searchText: '',
          useYearFilter: false,
          entitiesKey: 'entities',
          entityNamePlural: 'Entities',
          t: (key: string) => key,
        }),
      { wrapper }
    )

    await waitFor(() => expect(getAll).toHaveBeenCalledTimes(1))

    for (let i = 0; i < 5; i++) {
      rerender()
    }

    await new Promise((resolve) => setTimeout(resolve, 50))

    expect(getAll).toHaveBeenCalledTimes(1)
  })

  it('reloads exactly once per refreshKey change, not on re-renders with the same key', async () => {
    // DrawResults feeds EntityList client-side data it updates in place
    // (inline status/delivery-method edits, filters); without a refreshKey
    // the table kept showing stale rows after a successful save.
    const getAll = vi.fn<EntityListService<FakeEntity>['getAll']>().mockResolvedValue({
      entities: [{ id: 1, name: 'Test' }],
      total: 1,
      page: 1,
      per_page: 20,
      total_pages: 1,
    })
    const service: EntityListService<FakeEntity> = { getAll, delete: vi.fn() }
    const firstKey = [{ id: 1 }]

    const { rerender } = renderHook(
      (props: { refreshKey: unknown }) =>
        useEntityListData<FakeEntity>({
          service,
          defaultPageSize: 20,
          searchText: '',
          useYearFilter: false,
          entitiesKey: 'entities',
          entityNamePlural: 'Entities',
          refreshKey: props.refreshKey,
          t: (key: string) => key,
        }),
      { wrapper, initialProps: { refreshKey: firstKey as unknown } }
    )
    await waitFor(() => expect(getAll).toHaveBeenCalledTimes(1))

    rerender({ refreshKey: firstKey })
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(getAll).toHaveBeenCalledTimes(1)

    rerender({ refreshKey: [{ id: 1 }] })
    await waitFor(() => expect(getAll).toHaveBeenCalledTimes(2))
  })
})
