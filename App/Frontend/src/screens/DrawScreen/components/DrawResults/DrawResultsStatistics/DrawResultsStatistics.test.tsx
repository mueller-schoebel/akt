/**
 * DrawResultsStatistics.test.tsx
 * Tests for DrawResultsStatistics component
 */

import { describe, it, expect } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { DrawResultsStatistics } from './DrawResultsStatistics'
import type { DrawResult } from '@shared/types/draw'
import userEvent from '@testing-library/user-event'
import i18n from '@shared/i18n/i18n'

/**
 * Hovers an element and waits until a tooltip with the given text is shown.
 * @param el - Element to hover.
 * @param text - Expected tooltip text.
 */
async function expectHelpOnHover(el: HTMLElement, text: string) {
  await userEvent.hover(el)
  await waitFor(() =>
    expect(screen.getAllByRole('tooltip').some((tip) => tip.textContent?.includes(text))).toBe(true)
  )
}

const mockDraw: DrawResult = {
  id: 1,
  year: 2025,
  draw_at: '2025-01-01T10:00:00Z',
  results: {
    year: 2025,
    draw_at: '2025-01-01T10:00:00Z',
    total_items: 24,
    total_assignments: 20,
    assignments: [],
    statistics: {
      unique_winners: 18,
      days_with_draws: 20,
      items_assigned: 20,
      items_unassigned: 4,
    },
  },
  created_at: '2025-01-01T10:00:00Z',
  updated_at: '2025-01-01T10:00:00Z',
}

describe('DrawResultsStatistics', () => {
  it('renders total items statistic', () => {
    render(<DrawResultsStatistics latestDraw={mockDraw} />)

    expect(screen.getByText('Verschiedene Preise')).toBeInTheDocument()
    expect(screen.getByText('24')).toBeInTheDocument()
  })

  it('renders assigned items statistic', () => {
    render(<DrawResultsStatistics latestDraw={mockDraw} />)

    expect(screen.getByText('Einzelpreise zugewiesen')).toBeInTheDocument()
    // Use getAllByText to handle multiple '20' values
    const twentyTexts = screen.getAllByText('20')
    expect(twentyTexts.length).toBeGreaterThan(0)
  })

  it('renders winners statistic', () => {
    render(<DrawResultsStatistics latestDraw={mockDraw} />)

    expect(screen.getByText('Gewinner')).toBeInTheDocument()
    expect(screen.getByText('18')).toBeInTheDocument()
  })

  it('renders days with prizes statistic', () => {
    render(<DrawResultsStatistics latestDraw={mockDraw} />)

    expect(screen.getByText('Tage mit Preisen')).toBeInTheDocument()
    // Use getAllByText to handle multiple '20' values
    const twentyTexts = screen.getAllByText('20')
    expect(twentyTexts.length).toBeGreaterThan(0)
  })

  it('renders all four cards', () => {
    const { container } = render(<DrawResultsStatistics latestDraw={mockDraw} />)

    const cards = container.querySelectorAll('[class*="ant-card"]')
    expect(cards.length).toBeGreaterThanOrEqual(4)
  })

  it('handles different statistics values', () => {
    const customDraw: DrawResult = {
      ...mockDraw,
      results: {
        year: 2025,
        draw_at: '2025-01-01T10:00:00Z',
        total_items: 50,
        total_assignments: 45,
        assignments: [],
        statistics: {
          unique_winners: 40,
          days_with_draws: 24,
          items_assigned: 45,
          items_unassigned: 5,
        },
      },
    }

    render(<DrawResultsStatistics latestDraw={customDraw} />)

    expect(screen.getByText('50')).toBeInTheDocument()
    expect(screen.getByText('45')).toBeInTheDocument()
    expect(screen.getByText('40')).toBeInTheDocument()
    expect(screen.getByText('24')).toBeInTheDocument()
  })
})

describe('DrawResultsStatistics help tooltips', () => {
  it.each([
    [0, 'help.draw.statTotalItems'],
    [1, 'help.draw.statAssignedItems'],
    [2, 'help.draw.statWinners'],
    [3, 'help.draw.statDaysWithPrizes'],
  ])('shows statistic help #%i (%s) on hover', async (index, key) => {
    render(<DrawResultsStatistics latestDraw={mockDraw} />)
    const helpButtons = screen.getAllByRole('button', { name: 'Hilfe' })
    await expectHelpOnHover(helpButtons[index], i18n.t(key))
  })
})
