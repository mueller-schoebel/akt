import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { BlockList } from './BlockList'
import { blockService } from '@shared/services/block'
import type { Block } from '@shared/types/block'
import { App } from 'antd'
import { YearProvider, useYear } from '@shared/context'
import { useIsMobile } from '@shared/hooks'
import { StaticAuthProvider } from '@/tests/staticAuth'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

const mockBlocks: Block[] = [
  {
    id: 1,
    name: 'Test Block 1',
    start_day: 5,
    end_day: 10,
    created_at: '2025-01-01',
    updated_at: '2025-01-01',
  },
]

/**
 * Wraps BlockList with the YearProvider it now needs to check draw-lock status (AT-146).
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

/**
 * Stands in for the header's year selector.
 * @returns One button per year.
 */
function YearSwitch() {
  const { setYear } = useYear()
  return [2024, 2023].map((year) => (
    <button key={year} type="button" onClick={() => setYear(year)}>
      year {year}
    </button>
  ))
}

describe('BlockList', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    server.use(
      http.get('*/api/blocks', () => {
        return HttpResponse.json({
          blocks: mockBlocks,
          total: 1,
          page: 1,
          per_page: 50,
          total_pages: 1,
        })
      }),
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 }))
    )
  })

  it('fetches and renders blocks list, paginated (AT-176)', async () => {
    const spy = vi.spyOn(blockService, 'getAllBlocks')
    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    await waitFor(() => expect(spy).toHaveBeenCalled())
    await waitFor(() => {
      expect(screen.getByText('Test Block 1')).toBeInTheDocument()
    })

    expect(screen.getByText('05 - 10')).toBeInTheDocument()
  })

  it('does not flash the add-block button while the draw-status check is still loading', () => {
    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    expect(screen.queryByText('Neuer Block')).not.toBeInTheDocument()
  })

  it('renders add block button when the year has no draw yet', async () => {
    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Neuer Block')).toBeInTheDocument()
    })
  })

  it('hides the add-block button and shows a lock banner once the year has a draw', async () => {
    server.use(
      http.get('*/api/draws/*/latest', () =>
        HttpResponse.json({ id: 1, year: 2025, draw_at: '2025-12-01T00:00:00Z' })
      )
    )

    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Block 1')).toBeInTheDocument()
    })

    expect(screen.queryByText('Neuer Block')).not.toBeInTheDocument()
    expect(screen.getByText(/Blöcke können bis Jahresende nicht angelegt/)).toBeInTheDocument()
  })

  it('hides the delete action once the year has a draw', async () => {
    server.use(
      http.get('*/api/draws/*/latest', () =>
        HttpResponse.json({ id: 1, year: 2025, draw_at: '2025-12-01T00:00:00Z' })
      )
    )

    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Block 1')).toBeInTheDocument()
    })

    expect(screen.queryByRole('button', { name: /löschen/i })).not.toBeInTheDocument()
  })

  it('shows the delete action when the year has no draw yet', async () => {
    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Block 1')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /löschen/i })).toBeInTheDocument()
    })
  })

  it('shows a translated (not raw backend) error message when delete fails', async () => {
    server.use(
      http.delete('*/api/blocks/1', () =>
        HttpResponse.json(
          { error: 'raw backend text', error_code: 'block.locked_after_draw' },
          { status: 400 }
        )
      )
    )

    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Test Block 1')).toBeInTheDocument()
    })

    const deleteBtn = await screen.findByRole('button', { name: /löschen/i })
    fireEvent.click(deleteBtn)

    const confirmBtn = await screen.findByRole('button', { name: 'Ja' })
    fireEvent.click(confirmBtn)

    await waitFor(() => {
      expect(
        screen.getByText(
          'Für das aktuelle Jahr wurde bereits eine Ziehung durchgeführt. Blöcke können nicht mehr angelegt, bearbeitet oder gelöscht werden.'
        )
      ).toBeInTheDocument()
    })
    expect(screen.queryByText('raw backend text')).not.toBeInTheDocument()
  })

  it('renders blocks as cards on mobile', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    render(
      <TestWrapper>
        <BlockList />
      </TestWrapper>
    )

    await waitFor(() => expect(screen.getByText('Test Block 1')).toBeInTheDocument())
    expect(screen.getByText('05 - 10')).toBeInTheDocument()
    expect(document.querySelector('.ant-table')).not.toBeInTheDocument()
  })

  describe('lock follows the calendar year, like the server', () => {
    const drawOnlyIn = (year: number) =>
      http.get('*/api/draws/:year/latest', ({ params }) =>
        Number(params.year) === year
          ? HttpResponse.json({ id: 1, year, draw_at: `${year}-12-01T00:00:00Z` })
          : new HttpResponse(null, { status: 404 })
      )

    afterEach(() => {
      vi.useRealTimers()
      localStorage.clear()
    })

    it('locks when the calendar year is drawn and a later year is selected', async () => {
      vi.useFakeTimers({ toFake: ['Date'] })
      vi.setSystemTime(new Date('2026-12-20T12:00:00Z'))
      localStorage.setItem('tombola_current_year', '2027')
      server.use(drawOnlyIn(2026))

      render(
        <TestWrapper>
          <BlockList />
        </TestWrapper>
      )

      await screen.findByText('Test Block 1')
      expect(
        await screen.findByText(/Für 2026 wurde bereits eine Ziehung durchgeführt/)
      ).toBeInTheDocument()
      expect(screen.queryByText('Neuer Block')).not.toBeInTheDocument()
      expect(screen.queryByRole('button', { name: /löschen/i })).not.toBeInTheDocument()
    })

    it('stays open in a drawn earlier year while the calendar year has no draw', async () => {
      vi.useFakeTimers({ toFake: ['Date'] })
      vi.setSystemTime(new Date('2026-06-01T12:00:00Z'))
      localStorage.setItem('tombola_current_year', '2025')
      server.use(drawOnlyIn(2025))

      render(
        <TestWrapper>
          <BlockList />
        </TestWrapper>
      )

      expect(await screen.findByText('Neuer Block')).toBeInTheDocument()
      expect(screen.queryByText(/wurde bereits eine Ziehung/)).not.toBeInTheDocument()
    })
  })

  it('lists only the prizes of the selected year, also after switching years', async () => {
    localStorage.setItem('tombola_current_year', '2025')
    const assignment = (id: number, name: string, year: number) => ({
      id,
      item_id: id,
      block_id: 1,
      quantity: 1,
      created_at: '2025-01-01',
      item: { id, name, year, unit_price: 5 },
    })
    server.use(
      http.get('*/api/blocks/1', () =>
        HttpResponse.json({
          ...mockBlocks[0],
          item_assignments: [assignment(1, 'Preis 2025', 2025), assignment(2, 'Preis 2024', 2024)],
        })
      )
    )

    render(
      <TestWrapper>
        <BlockList />
        <YearSwitch />
      </TestWrapper>
    )

    await screen.findByText('Test Block 1')
    fireEvent.click(document.querySelector('.ant-table-row-expand-icon')!)
    expect(await screen.findByText('Preis 2025')).toBeInTheDocument()
    expect(screen.queryByText('Preis 2024')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'year 2024' }))
    expect(await screen.findByText('Preis 2024')).toBeInTheDocument()
    expect(screen.queryByText('Preis 2025')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'year 2023' }))
    expect(await screen.findByText('Keine Preise aus 2023 in diesem Block')).toBeInTheDocument()
    localStorage.clear()
  })
})

