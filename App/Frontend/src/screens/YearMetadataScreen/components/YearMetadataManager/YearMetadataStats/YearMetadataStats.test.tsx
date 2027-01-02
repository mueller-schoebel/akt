import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { YearMetadataStats } from './YearMetadataStats'

/**
 * Renders the stats of a year with highest number 20.
 * @param numbersAbove - Stored numbers above the highest number.
 */
function renderStats(numbersAbove?: number[]) {
  render(
    <YearMetadataStats
      metadata={{
        id: 1,
        year: 2030,
        highest_ticket_number: 20,
        max_double_winners: 0,
        max_triple_winners: 0,
        numbers_above_highest: numbersAbove,
        created_at: '2030-01-01T00:00:00Z',
        updated_at: '2030-01-01T00:00:00Z',
      }}
      t={i18n.t.bind(i18n)}
    />
  )
}

describe('YearMetadataStats', () => {
  it('warns about stored numbers above the highest number', () => {
    renderStats([21, 999])

    expect(screen.getByRole('alert')).toHaveTextContent('21, 999')
  })

  it.each([[undefined], [[]]])('shows no warning without such numbers (%s)', (numbers) => {
    renderStats(numbers)

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
