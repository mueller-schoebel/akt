import { describe, it, expect } from 'vitest'
import { renderHook } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import type { ReactNode } from 'react'
import i18n from '@shared/i18n/i18n'
import type { Organization } from '@shared/types'
import { useOrganizationTableColumns } from './useOrganizationTableColumns'

function wrapper({ children }: { children: ReactNode }) {
  return <I18nextProvider i18n={i18n}>{children}</I18nextProvider>
}

function makeOrg(overrides: Partial<Organization>): Organization {
  return {
    id: '1',
    name: 'Org',
    slug: 'org',
    created_at: '2026-01-01T00:00:00Z',
    deleted_at: null,
    is_demo: false,
    pwa_enabled: false,
    currency: 'EUR',
    stats: {
      user_count: 0,
      item_count: 0,
      prize_units: 0,
      donor_count: 0,
      customer_count: 0,
      total_item_value: 0,
      years: [],
    },
    ...overrides,
  }
}

function getColumns() {
  const { result } = renderHook(
    () =>
      useOrganizationTableColumns({
        t: i18n.t.bind(i18n),
        onTogglePwaEnabled: () => {},
        togglingPwaEnabledId: null,
        onXlsxImportSaved: () => {},
      }),
    { wrapper }
  )
  return result.current
}

function sorterFor(key: string) {
  const column = getColumns().find((col) => col.key === key)
  expect(column?.sorter).toBeDefined()
  return column!.sorter as (a: Organization, b: Organization) => number
}

describe('useOrganizationTableColumns sorters', () => {
  it('sorts slug alphabetically', () => {
    const sorter = sorterFor('slug')
    const a = makeOrg({ slug: 'aaa' })
    const b = makeOrg({ slug: 'zzz' })
    expect(sorter(a, b)).toBeLessThan(0)
  })

  it('sorts by user_count numerically', () => {
    const sorter = sorterFor('user_count')
    const a = makeOrg({ stats: { ...makeOrg({}).stats!, user_count: 1 } })
    const b = makeOrg({ stats: { ...makeOrg({}).stats!, user_count: 5 } })
    expect(sorter(a, b)).toBeLessThan(0)
  })

  it('sorts by total_item_value numerically', () => {
    const sorter = sorterFor('total_item_value')
    const a = makeOrg({ stats: { ...makeOrg({}).stats!, total_item_value: 10 } })
    const b = makeOrg({ stats: { ...makeOrg({}).stats!, total_item_value: 200 } })
    expect(sorter(a, b)).toBeLessThan(0)
  })

  it('sorts by years by active-year count', () => {
    const sorter = sorterFor('years')
    const a = makeOrg({ stats: { ...makeOrg({}).stats!, years: [2024] } })
    const b = makeOrg({ stats: { ...makeOrg({}).stats!, years: [2023, 2024, 2025] } })
    expect(sorter(a, b)).toBeLessThan(0)
  })

  it('sorts active organizations before deleted ones', () => {
    const sorter = sorterFor('status')
    const active = makeOrg({ deleted_at: null })
    const deleted = makeOrg({ deleted_at: '2026-07-01T00:00:00Z' })
    expect(sorter(active, deleted)).toBeLessThan(0)
    expect(sorter(deleted, active)).toBeGreaterThan(0)
  })
})

describe('useOrganizationTableColumns renders', () => {
  it('renders total_item_value column with each org\'s own currency', () => {
    const columns = getColumns()
    const totalItemValueColumn = columns.find((col) => col.key === 'total_item_value')
    expect(totalItemValueColumn?.render).toBeDefined()

    // Test EUR organization
    const eurOrg = makeOrg({
      currency: 'EUR',
      stats: { ...makeOrg({}).stats!, total_item_value: 100 },
    })
    const eurRender = totalItemValueColumn!.render!(100, eurOrg, 0)
    expect(eurRender).toContain('€')

    // Test USD organization
    const usdOrg = makeOrg({
      currency: 'USD',
      stats: { ...makeOrg({}).stats!, total_item_value: 100 },
    })
    const usdRender = totalItemValueColumn!.render!(100, usdOrg, 1)
    expect(usdRender).toContain('$')
  })
})
