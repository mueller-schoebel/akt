/**
 * WinningNumbersRenderer Component Tests
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { WinningNumbersRenderer } from './WinningNumbersRenderer'

describe('WinningNumbersRenderer', () => {
  it('renders no winning numbers message when empty', () => {
    render(<WinningNumbersRenderer winningNumbers={[]} />)
    expect(screen.getByText('Keine Gewinnzahlen')).toBeInTheDocument()
  })

  it('renders no winning numbers message when undefined', () => {
    render(<WinningNumbersRenderer winningNumbers={undefined} />)
    expect(screen.getByText('Keine Gewinnzahlen')).toBeInTheDocument()
  })

  it('renders winning number tags', () => {
    const winningNumbers = [
      { id: 1, number: 5, year: 2024 },
      { id: 2, number: 15, year: 2024 },
    ]
    const { container } = render(<WinningNumbersRenderer winningNumbers={winningNumbers} />)

    // Look for tags containing the winning numbers
    const tags = container.querySelectorAll('.ant-tag')
    expect(tags.length).toBeGreaterThanOrEqual(2)

    // Check that the text content includes our numbers
    const tagContents = Array.from(tags).map((tag) => tag.textContent)
    expect(tagContents.join('')).toContain('5')
    expect(tagContents.join('')).toContain('15')
  })

  it.each([
    ['read-only', undefined],
    ['editable', vi.fn()],
  ])('marks only the number claimed after the draw (%s)', (_mode, onRemove) => {
    const winningNumbers = [
      { id: 1, number: 5, year: 2025, late_claimed_at: null },
      { id: 2, number: 15, year: 2025, late_claimed_at: '2025-12-20T12:00:00+00:00' },
    ]
    render(<WinningNumbersRenderer winningNumbers={winningNumbers} onRemove={onRemove} />)

    const marker = screen.getByText(/Nach der Ziehung eingelöst/)
    expect(marker.closest('.ant-space-item')).toHaveTextContent(/^15/)
  })

  it('displays trophy icon in tags', () => {
    const winningNumbers = [{ id: 1, number: 5, year: 2024 }]
    const { container } = render(<WinningNumbersRenderer winningNumbers={winningNumbers} />)

    expect(container.querySelector('.anticon-trophy')).toBeInTheDocument()
  })

  it('calls onRemove when tag is clicked and confirmed', async () => {
    const handleRemove = vi.fn()
    const user = userEvent.setup()
    const winningNumbers = [{ id: 1, number: 5, year: 2024 }]

    render(<WinningNumbersRenderer winningNumbers={winningNumbers} onRemove={handleRemove} />)

    const tag = screen.getByText('5')
    await user.click(tag)

    // Click OK button on confirmation dialog
    const okButton = await screen.findByRole('button', { name: /ja/i })
    await user.click(okButton)

    expect(handleRemove).toHaveBeenCalledWith(1)
  })

  it('does not call onRemove when tag is clicked but cancelled', async () => {
    const handleRemove = vi.fn()
    const user = userEvent.setup()
    const winningNumbers = [{ id: 1, number: 5, year: 2024 }]

    render(<WinningNumbersRenderer winningNumbers={winningNumbers} onRemove={handleRemove} />)

    const tag = screen.getByText('5')
    await user.click(tag)

    // Click NO button on confirmation dialog
    const cancelButton = screen.getByRole('button', { name: /nein/i })
    await user.click(cancelButton)

    expect(handleRemove).not.toHaveBeenCalled()
  })
})
