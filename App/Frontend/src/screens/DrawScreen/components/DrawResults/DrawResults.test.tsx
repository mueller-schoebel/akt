import { describe, it, expect, vi, beforeAll, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, within, act } from '@testing-library/react'
import type { ReactNode } from 'react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { eventBus, EVENTS } from '@shared/utils'
import { analyticsService } from '@shared/services/analytics'
import { useIsMobile } from '@shared/hooks'
import { DrawResults } from './DrawResults'
import type { DrawResult, DrawAssignment } from '@shared/types/draw'
import { StaticAuthProvider } from '@/tests/staticAuth'
import { userWithGrants } from '@/tests/staticAuthUsers'
import { drawService } from '@shared/services/draw'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

const mockDrawResult: DrawResult = {
  id: 1,
  year: 2026,
  draw_at: '2026-08-06T00:00:00Z',
  created_at: '2026-08-06T00:00:00Z',
  updated_at: '2026-08-06T00:00:00Z',
  results: {
    year: 2026,
    draw_at: '2026-08-06T00:00:00Z',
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
}

/**
 * Wraps DrawResults with the antd `App` context it needs for message hooks,
 * and the (static) auth context it needs for useAuth() hooks.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <App>
      <StaticAuthProvider>{children}</StaticAuthProvider>
    </App>
  )
}

describe('DrawResults', () => {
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
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
  })

  it('emits EVENTS.DRAW_UPDATED after successfully executing a draw', async () => {
    server.use(
      http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 })),
      http.post('*/api/draws/*', () => HttpResponse.json(mockDrawResult)),
      // AT-136: the execute button is disabled until year metadata exists.
      http.get('*/api/years/*/metadata', () =>
        HttpResponse.json({
          id: 1,
          year: 2026,
          highest_ticket_number: 100,
          max_double_winners: 0,
          max_triple_winners: 0,
          created_at: '2026-08-06T00:00:00Z',
          updated_at: '2026-08-06T00:00:00Z',
        })
      )
    )

    const onDrawUpdated = vi.fn()
    const unsubscribe = eventBus.on(EVENTS.DRAW_UPDATED, onDrawUpdated)

    render(<DrawResults year={2026} />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Auslosung starten/ })).not.toBeDisabled()
    })
    fireEvent.click(screen.getByRole('button', { name: /Auslosung starten/ }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Ja, jetzt auslosen/ })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Ja, jetzt auslosen/ }))

    await waitFor(() => {
      expect(onDrawUpdated).toHaveBeenCalled()
    })

    unsubscribe()
  })

  describe('usability tracking (AT-268)', () => {
    const metadata = {
      id: 1,
      year: 2026,
      highest_ticket_number: 100,
      max_double_winners: 0,
      max_triple_winners: 0,
      created_at: '2026-08-06T00:00:00Z',
      updated_at: '2026-08-06T00:00:00Z',
    }

    it('reports a draw start/completion and the force re-run confirmation by error code only', async () => {
      const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
      let calls = 0
      server.use(
        http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 })),
        http.get('*/api/years/*/metadata', () => HttpResponse.json(metadata)),
        http.post('*/api/draws/*', () =>
          ++calls === 1
            ? HttpResponse.json(
                { error: 'Draw for 2026 exists', error_code: 'draw.already_exists' },
                { status: 409 }
              )
            : HttpResponse.json(mockDrawResult)
        )
      )

      render(<DrawResults year={2026} />, { wrapper: TestWrapper })
      await waitFor(() =>
        expect(screen.getByRole('button', { name: /Auslosung starten/ })).not.toBeDisabled()
      )
      fireEvent.click(screen.getByRole('button', { name: /Auslosung starten/ }))
      fireEvent.click(await screen.findByRole('button', { name: /Ja, jetzt auslosen/ }))
      fireEvent.click(await screen.findByRole('button', { name: /Ja, neu auslosen/ }))

      await waitFor(() => expect(track).toHaveBeenCalledWith('draw_completed', { is_rerun: true }))
      expect(track.mock.calls.map(([name]) => name)).toEqual([
        'draw_started',
        'draw_failed',
        'draw_started',
        'draw_completed',
      ])
      expect(track).toHaveBeenNthCalledWith(1, 'draw_started', { is_rerun: false })
      expect(track).toHaveBeenNthCalledWith(2, 'draw_failed', { error_code: 'draw.already_exists' })
      expect(track).toHaveBeenNthCalledWith(3, 'draw_started', { is_rerun: true })
      vi.restoreAllMocks()
    })
  })

  it('reflects an accepted change request in the table without reloading the page', async () => {
    // Regression: EntityList only re-read DrawResults' locally updated
    // assignments on a full page reload, so inline saves looked like no-ops.
    const pending = {
      id: 7,
      item_id: 1,
      item_name: 'Adventskranz',
      item_value: 25,
      winning_number: 42,
      customer_id: 1,
      customer_name: 'Erika Muster',
      customer_address: null,
      day: 3,
      notes: null,
      status: 'problem' as const,
      delivery_method: 'Versand',
      pending_change_request: {
        delivery_method: 'Abholung',
        street: null,
        city: null,
        postal_code: null,
        requested_at: '2026-09-01T10:00:00+00:00',
      },
      address_snapshot: null,
    }
    server.use(
      http.get('*/api/draws/*/latest', () =>
        HttpResponse.json({
          ...mockDrawResult,
          results: { ...mockDrawResult.results, assignments: [pending] },
        })
      ),
      http.get('*/api/years/*/metadata', () => new HttpResponse(null, { status: 404 })),
      http.post('*/api/draw-assignments/7/accept-change', () =>
        HttpResponse.json({ ...pending, delivery_method: 'Abholung', pending_change_request: null })
      )
    )

    render(<DrawResults year={2026} />, { wrapper: TestWrapper })

    expect(await screen.findByText('Versand → Abholung', {}, { timeout: 5000 })).toBeInTheDocument()
    expect(screen.getByText('Offene Änderungsanfragen von Gewinnern: 1')).toBeInTheDocument()

    // AGENTS.md §4: fireEvent for row action buttons (icon-only, named by the icon).
    fireEvent.click(
      screen.getByRole('button', { name: /Änderungswunsch des Gewinners übernehmen/ })
    )

    await waitFor(() => expect(screen.queryByText('Versand → Abholung')).not.toBeInTheDocument(), {
      timeout: 5000,
    })
    expect(screen.queryByText('Offene Änderungsanfragen von Gewinnern: 1')).not.toBeInTheDocument()
  })

  it('shows a read-only draws user the results without any edit control (AT-353)', async () => {
    const pending = {
      id: 8,
      item_id: 1,
      item_name: 'Adventskranz',
      item_value: 25,
      winning_number: 42,
      customer_id: 1,
      customer_name: 'Erika Muster',
      customer_address: null,
      day: 3,
      notes: null,
      address_snapshot: null,
      status: 'offen' as const,
      delivery_method: 'Versand',
      pending_change_request: {
        delivery_method: 'Abholung',
        street: null,
        city: null,
        postal_code: null,
        requested_at: '2026-09-01T10:00:00+00:00',
      },
    }
    server.use(
      http.get('*/api/draws/*/latest', () =>
        HttpResponse.json({
          ...mockDrawResult,
          results: { ...mockDrawResult.results, assignments: [pending] },
        })
      ),
      http.get('*/api/years/*/metadata', () => new HttpResponse(null, { status: 404 }))
    )

    render(
      <App>
        <StaticAuthProvider user={userWithGrants(['draws:read'])}>
          <DrawResults year={2026} />
        </StaticAuthProvider>
      </App>
    )

    expect(await screen.findByText('Versand → Abholung', {}, { timeout: 5000 })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Auslosung/ })).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: /Änderungswunsch des Gewinners übernehmen/ })
    ).not.toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Status' })).toBeDisabled()
  })

  describe('mobile card mode (AT-220, finding F-2)', () => {
    const baseAssignment: DrawAssignment = {
      id: 9,
      item_id: 1,
      item_name: 'Adventskranz',
      item_value: 25,
      winning_number: 42,
      customer_id: 1,
      customer_name: 'Erika Muster',
      customer_address: 'Musterstraße 1, 12345 Musterstadt',
      day: 3,
      notes: null,
      status: 'offen',
      delivery_method: 'Versand',
      pending_change_request: null,
      address_snapshot: null,
    }

    // The initial load (latest-draw fetch, DrawResults render, EntityList mount and its
    // async getAll) can exceed the 1000 ms default findBy budget under CPU load, so the
    // first waits in this block use the same 5000 ms as the rest of this file (#1045).
    const LOAD_TIMEOUT = { timeout: 5000 }

    it('renders draw assignments as cards with winner, item and status, expanding for editable details', async () => {
      mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
      server.use(
        http.get('*/api/draws/*/latest', () =>
          HttpResponse.json({
            ...mockDrawResult,
            results: { ...mockDrawResult.results, assignments: [baseAssignment] },
          })
        ),
        http.get('*/api/years/*/metadata', () => new HttpResponse(null, { status: 404 }))
      )

      render(<DrawResults year={2026} />, { wrapper: TestWrapper })

      expect(await screen.findByText(/Adventskranz/, {}, LOAD_TIMEOUT)).toBeInTheDocument()
      expect(document.querySelector('.ant-table')).not.toBeInTheDocument()
      expect(screen.getByText('#42')).toBeInTheDocument()
      expect(screen.getByText('Erika Muster')).toBeInTheDocument()

      fireEvent.click(screen.getByText(/Adventskranz/))

      expect(await screen.findByText('Musterstraße 1, 12345 Musterstadt')).toBeInTheDocument()
      // The editable status select shows the current value as an option label.
      expect(screen.getByText('Offen')).toBeInTheDocument()
    })

    it('supports inline editing of a field directly from the expanded card', async () => {
      const patchBodies: unknown[] = []
      mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
      server.use(
        http.get('*/api/draws/*/latest', () =>
          HttpResponse.json({
            ...mockDrawResult,
            results: { ...mockDrawResult.results, assignments: [baseAssignment] },
          })
        ),
        http.get('*/api/years/*/metadata', () => new HttpResponse(null, { status: 404 })),
        http.patch('*/api/draw-assignments/9', async ({ request }) => {
          patchBodies.push(await request.json())
          return HttpResponse.json({ ...baseAssignment, status: 'verteilt' })
        })
      )

      render(<DrawResults year={2026} />, { wrapper: TestWrapper })

      fireEvent.click(await screen.findByText(/Adventskranz/, {}, LOAD_TIMEOUT))
      const card = screen.getByText(/Adventskranz/).closest('.ant-card') as HTMLElement
      // Scoped to the card: the status select is its first combobox, and a page-wide
      // role query is several seconds per call in jsdom (visibility checks).
      const statusSelect = (await within(card).findAllByRole('combobox', {}, LOAD_TIMEOUT))[0]
      fireEvent.mouseDown(statusSelect)

      const option = await screen.findByText(/^Verteilt$/, {}, LOAD_TIMEOUT)
      fireEvent.click(option)

      // Wait for the PATCH itself and for the card to show the saved value, so the test
      // does not end while the request is still in flight.
      await waitFor(() => expect(patchBodies).toEqual([{ status: 'verteilt' }]), LOAD_TIMEOUT)
      await waitFor(
        () => expect(within(card).getByText('Verteilt')).toBeInTheDocument(),
        LOAD_TIMEOUT
      )
    })

    it('accepts a pending change request from the card actions', async () => {
      const pending: DrawAssignment = {
        ...baseAssignment,
        pending_change_request: {
          delivery_method: 'Abholung',
          street: null,
          city: null,
          postal_code: null,
          requested_at: '2026-09-01T10:00:00+00:00',
        },
      }
      mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
      server.use(
        http.get('*/api/draws/*/latest', () =>
          HttpResponse.json({
            ...mockDrawResult,
            results: { ...mockDrawResult.results, assignments: [pending] },
          })
        ),
        http.get('*/api/years/*/metadata', () => new HttpResponse(null, { status: 404 })),
        http.post('*/api/draw-assignments/9/accept-change', () =>
          HttpResponse.json({
            ...pending,
            delivery_method: 'Abholung',
            pending_change_request: null,
          })
        )
      )

      render(<DrawResults year={2026} />, { wrapper: TestWrapper })

      fireEvent.click(await screen.findByText(/Adventskranz/, {}, LOAD_TIMEOUT))
      expect(await screen.findByText('Versand → Abholung')).toBeInTheDocument()

      fireEvent.click(
        screen.getByRole('button', { name: /Änderungswunsch des Gewinners übernehmen/ })
      )

      await waitFor(() => {
        expect(screen.queryByText('Versand → Abholung')).not.toBeInTheDocument()
      }, LOAD_TIMEOUT)
    })
  })
})

describe('DrawResults double submit (#265)', () => {
  it('draws once on a double click', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    server.use(
      http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 })),
      http.get('*/api/years/*/metadata', () =>
        HttpResponse.json({ id: 1, year: 2026, highest_ticket_number: 100 })
      )
    )
    const execute = vi.spyOn(drawService, 'executeDraw')
    render(<DrawResults year={2026} />, { wrapper: TestWrapper })
    await waitFor(() =>
      expect(screen.getByRole('button', { name: /Auslosung starten/ })).not.toBeDisabled()
    )
    fireEvent.click(screen.getByRole('button', { name: /Auslosung starten/ }))
    const button = await screen.findByRole('button', { name: /Ja, jetzt auslosen/ })

    execute.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(execute).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(execute).toHaveBeenCalledTimes(1)
  })
})
