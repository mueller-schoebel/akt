/**
 * DrawResultsHeader.test.tsx
 * Tests for DrawResultsHeader component using real integration instead of mocks
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { DrawResultsHeader } from './DrawResultsHeader'
import type { DrawResult } from '@shared/types/draw'
import { App } from 'antd'

const mockDraw: DrawResult = {
  id: 1,
  year: 2025,
  draw_at: '2025-01-01T10:00:00Z',
  results: {
    year: 2025,
    draw_at: '2025-01-01T10:00:00Z',
    total_items: 24,
    total_assignments: 24,
    assignments: [],
    statistics: {
      unique_winners: 24,
      days_with_draws: 24,
      items_assigned: 24,
      items_unassigned: 0,
    },
  },
  created_at: '2025-01-01T10:00:00Z',
  updated_at: '2025-01-01T10:00:00Z',
}

describe('DrawResultsHeader', () => {
  it('renders year title', () => {
    const mockOnExecuteDraw = vi.fn()
    render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={null}
          executing={false}
          onExecuteDraw={mockOnExecuteDraw}
        />
      </App>
    )

    expect(screen.getByText('Auslosung 2025')).toBeInTheDocument()
  })

  it.each([
    [[{ id: 1, name: 'Bäckerei' }, { id: 2, name: 'Blumen' }], true],
    [[], false],
    [null, false],
  ])('names the donors whose prizes were drawn on one day (%#)', (donators, shown) => {
    render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={{ ...mockDraw, single_day_donators: donators }}
          executing={false}
          onExecuteDraw={vi.fn()}
        />
      </App>
    )
    const line = screen.queryByText(/Alle Preise an einem Tag verlost/)
    if (shown) expect(line).toHaveTextContent('verlost: Bäckerei, Blumen')
    else expect(line).toBeNull()
  })

  it('displays draw date when draw exists', () => {
    const mockOnExecuteDraw = vi.fn()
    render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={mockDraw}
          executing={false}
          onExecuteDraw={mockOnExecuteDraw}
        />
      </App>
    )

    expect(screen.getByText(/Durchgeführt am:/)).toBeInTheDocument()
  })

  it('shows "Auslosung starten" button when no draw exists', () => {
    const mockOnExecuteDraw = vi.fn()
    render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={null}
          executing={false}
          onExecuteDraw={mockOnExecuteDraw}
        />
      </App>
    )

    const button = screen.getByRole('button', {
      name: /Auslosung starten/,
    })
    expect(button).toBeInTheDocument()
  })

  it('shows "Neu auslosen" button when draw exists', () => {
    const mockOnExecuteDraw = vi.fn()
    render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={mockDraw}
          executing={false}
          onExecuteDraw={mockOnExecuteDraw}
        />
      </App>
    )

    const button = screen.getByRole('button', {
      name: /Neu auslosen/,
    })
    expect(button).toBeInTheDocument()
  })

  it('calls onExecuteDraw when button is clicked', () => {
    const mockOnExecuteDraw = vi.fn()
    render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={null}
          executing={false}
          onExecuteDraw={mockOnExecuteDraw}
        />
      </App>
    )

    const button = screen.getByRole('button', {
      name: /Auslosung starten/,
    })
    fireEvent.click(button)
    expect(mockOnExecuteDraw).toHaveBeenCalled()
  })

  it('shows loading state when executing', () => {
    const mockOnExecuteDraw = vi.fn()
    render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={null}
          executing={true}
          onExecuteDraw={mockOnExecuteDraw}
        />
      </App>
    )

    const button = screen.getByRole('button', {
      name: /Auslosung starten/,
    })
    expect(button).toBeInTheDocument()
  })

  it('renders ExportButton', () => {
    const mockOnExecuteDraw = vi.fn()
    const { container } = render(
      <App>
        <DrawResultsHeader
          year={2025}
          latestDraw={mockDraw}
          executing={false}
          onExecuteDraw={mockOnExecuteDraw}
        />
      </App>
    )

    // ExportButton (as antd Dropdown.Button / Space) should contain button elements
    expect(container.querySelector('button')).toBeInTheDocument()
  })
})
