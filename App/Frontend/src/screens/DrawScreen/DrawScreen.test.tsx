import { describe, it, expect, vi, beforeAll, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { App } from 'antd'
import { YearProvider } from '@shared/context'
import { DrawScreen } from './DrawScreen'
import { StaticAuthProvider } from '@/tests/staticAuth'

/**
 * Wraps DrawScreen with the YearProvider it needs for the current year,
 * and the (static) auth context it needs for useAuth() calls (e.g. DrawResults
 * reading the org's currency, AT-200).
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

describe('DrawScreen', () => {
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
    server.use(
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.get('*/api/years/*/metadata', () => new HttpResponse(null, { status: 404 }))
    )
  })

  it('keeps the year-metadata form expanded when the year has no draw yet', async () => {
    server.use(http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 })))

    render(
      <TestWrapper>
        <DrawScreen />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: /Erstellen/ })).toBeInTheDocument()
    expect(document.querySelector('.ant-collapse')).not.toBeInTheDocument()
  })

  it('offers the draw again once a failed load of the year settings is retried', async () => {
    let fail = true
    server.use(
      http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 })),
      http.get('*/api/years/*/metadata', () =>
        fail
          ? new HttpResponse(null, { status: 500 })
          : HttpResponse.json({
              id: 1,
              year: 2025,
              highest_ticket_number: 20,
              max_double_winners: 0,
              max_triple_winners: 0,
              created_at: '2025-01-01T00:00:00Z',
              updated_at: '2025-01-01T00:00:00Z',
            })
      )
    )
    render(
      <TestWrapper>
        <DrawScreen />
      </TestWrapper>
    )

    const retry = await screen.findByRole('button', { name: 'Erneut versuchen' })
    expect(await screen.findByRole('button', { name: /Auslosung starten/ })).toBeDisabled()

    fail = false
    fireEvent.click(retry)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Auslosung starten/ })).toBeEnabled()
    })
  })

  it('collapses the year-metadata form once the year has a draw', async () => {
    server.use(
      http.get('*/api/draws/*/latest', () =>
        HttpResponse.json({
          id: 1,
          year: 2025,
          draw_at: '2025-12-01T00:00:00Z',
          created_at: '2025-12-01T00:00:00Z',
          updated_at: '2025-12-01T00:00:00Z',
          results: {
            year: 2025,
            draw_at: '2025-12-01T00:00:00Z',
            total_items: 0,
            total_assignments: 0,
            assignments: [],
            statistics: {
              items_assigned: 0,
              items_unassigned: 0,
              unique_winners: 0,
              days_with_draws: 0,
            },
          },
        })
      )
    )

    render(
      <TestWrapper>
        <DrawScreen />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-collapse')).toBeInTheDocument()
    })
    expect(screen.queryByRole('button', { name: /Erstellen/ })).not.toBeInTheDocument()
  })
})
