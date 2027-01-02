import { describe, it, expect, vi, beforeAll, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { App } from 'antd'
import { YearProvider } from '@shared/context'
import { useIsMobile } from '@shared/hooks'
import { ItemList } from './ItemList'
import type { Item } from '@shared/types'
import { StaticAuthProvider } from '@/tests/staticAuth'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

const mockItem: Item = {
  id: 1,
  name: 'Test Prize',
  quantity: 5,
  donator_id: 1,
  raffle_start_day: 1,
  raffle_end_day: 24,
  year: 2025,
  unit_price: 10,
  block_assignments: [],
  notes: 'Fragile — handle with care',
  total_price: 50,
  assigned_quantity: 0,
  available_quantity: 5,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
}

/**
 * Wraps ItemList with the YearProvider it needs for the current year and
 * draw-lock status (AT-146).
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <App>
      <StaticAuthProvider>
        <YearProvider>{children}</YearProvider>
      </StaticAuthProvider>
    </App>
  )
}

describe('ItemList', () => {
  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  })

  beforeEach(() => {
    vi.clearAllMocks()
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    server.use(
      http.get('*/api/items', () =>
        HttpResponse.json({ items: [mockItem], total: 1, page: 1, per_page: 10 })
      ),
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 }))
    )
  })

  it('shows that all units of a prize are drawn on one day', async () => {
    server.use(
      http.get('*/api/items', () =>
        HttpResponse.json({
          items: [{ ...mockItem, raffle_as_single_block: true }],
          total: 1,
          page: 1,
          per_page: 10,
        })
      )
    )
    render(
      <TestWrapper>
        <ItemList />
      </TestWrapper>
    )
    expect(await screen.findByText('Alle an einem Tag')).toBeInTheDocument()
  })

  it('does not flash the create button while the draw-status check is still loading', () => {
    render(
      <TestWrapper>
        <ItemList />
      </TestWrapper>
    )

    expect(screen.queryByRole('button', { name: /Neuer Preis/ })).not.toBeInTheDocument()
  })

  it("requests the items of the selected year, not the backend's default year", async () => {
    const requestedYears: Array<string | null> = []
    server.use(
      http.get('*/api/items', ({ request }) => {
        requestedYears.push(new URL(request.url).searchParams.get('year'))
        return HttpResponse.json({ items: [mockItem], total: 1, page: 1, per_page: 10 })
      })
    )

    render(
      <TestWrapper>
        <ItemList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Prize')).toBeInTheDocument()
    })
    // The year comes from YearContext (client-side selection), so it must always be sent.
    expect(requestedYears.length).toBeGreaterThan(0)
    expect(requestedYears.every((year) => /^\d{4}$/.test(year ?? ''))).toBe(true)
  })

  it('renders the create button when the year has no draw yet', async () => {
    render(
      <TestWrapper>
        <ItemList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Prize')).toBeInTheDocument()
    })
    expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    expect(screen.getByText('Fragile — handle with care')).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Neuer Preis/ })).toBeInTheDocument()
    })
  })

  it('shows a donator logo avatar in the donator column when the item has a donator', async () => {
    server.use(
      http.get('*/api/items', () =>
        HttpResponse.json({
          items: [
            {
              ...mockItem,
              donator: {
                id: 1,
                name: 'Firma 1',
                has_logo: false,
                raffle_items_on_single_day: false,
                created_at: '2025-01-01',
                updated_at: '2025-01-01',
              },
            },
          ],
          total: 1,
          page: 1,
          per_page: 10,
        })
      )
    )

    render(
      <TestWrapper>
        <ItemList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Prize')).toBeInTheDocument()
    })

    expect(screen.getByLabelText('shop')).toBeInTheDocument()
  })

  it('hides create/edit/delete actions and shows a lock banner once the year has a draw', async () => {
    server.use(
      http.get('*/api/draws/*/latest', () =>
        HttpResponse.json({ id: 1, year: 2025, draw_at: '2025-12-01T00:00:00Z' })
      )
    )

    render(
      <TestWrapper>
        <ItemList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Prize')).toBeInTheDocument()
    })
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })

    expect(
      screen.getByText(
        'Für dieses Jahr wurde bereits eine Ziehung durchgeführt. Preise können nicht mehr angelegt, bearbeitet oder gelöscht werden.'
      )
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Neuer Preis/ })).not.toBeInTheDocument()
  })

  it('renders items as cards on mobile with the donator next to the name, and expands for details', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    server.use(
      http.get('*/api/items', () =>
        HttpResponse.json({
          items: [
            {
              ...mockItem,
              donator: {
                id: 1,
                name: 'Firma 1',
                has_logo: false,
                raffle_items_on_single_day: false,
                created_at: '2025-01-01',
                updated_at: '2025-01-01',
              },
            },
          ],
          total: 1,
          page: 1,
          per_page: 10,
        })
      )
    )

    render(
      <TestWrapper>
        <ItemList />
      </TestWrapper>
    )

    await waitFor(() => expect(screen.getByText('Test Prize')).toBeInTheDocument())
    expect(screen.getByText('Firma 1')).toBeInTheDocument()
    expect(document.querySelector('.ant-table')).not.toBeInTheDocument()
    // Notes are expanded-only content.
    expect(screen.queryByText('Fragile — handle with care')).not.toBeInTheDocument()

    await waitFor(() => {
      const fabs = screen.getAllByRole('button', { name: /Neuer Preis/ })
      expect(fabs).toHaveLength(1)
      expect(fabs[0]).toHaveClass('ant-float-btn')
    })

    fireEvent.click(screen.getByText('Test Prize'))
    await waitFor(() => expect(screen.getByText('Fragile — handle with care')).toBeInTheDocument())
  })
})
