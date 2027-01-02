/**
 * WinningNumbersRenderer Component Tests
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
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

  it('offers numbers and the add action as named buttons', () => {
    render(
      <WinningNumbersRenderer
        winningNumbers={[{ id: 1, number: 5, year: 2024 }]}
        onRemove={vi.fn()}
        onAdd={vi.fn()}
      />
    )

    expect(screen.getByRole('button', { name: 'Gewinnzahl 5 (2024) entfernen' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Gewinnzahl hinzufügen' })).toBeInTheDocument()
  })

  it('removes a number with the keyboard only', async () => {
    const handleRemove = vi.fn()
    const user = userEvent.setup()
    render(
      <WinningNumbersRenderer
        winningNumbers={[{ id: 1, number: 5, year: 2024 }]}
        onRemove={handleRemove}
      />
    )

    await user.tab()
    await user.keyboard('{Enter}')
    await waitFor(() => expect(screen.getByRole('button', { name: /nein/i })).toHaveFocus())
    await user.tab()
    await user.keyboard('{Enter}')

    expect(handleRemove).toHaveBeenCalledWith(1)
  })

  it('closes the confirmation with Escape and returns to the number', async () => {
    const handleRemove = vi.fn()
    const user = userEvent.setup()
    render(
      <WinningNumbersRenderer
        winningNumbers={[{ id: 1, number: 5, year: 2024 }]}
        onRemove={handleRemove}
      />
    )
    const number = screen.getByRole('button', { name: /Gewinnzahl 5/ })

    await user.click(number)
    await waitFor(() => expect(screen.getByRole('button', { name: /nein/i })).toHaveFocus())
    await user.keyboard('{Escape}')

    await waitFor(() => expect(number).toHaveFocus())
    expect(handleRemove).not.toHaveBeenCalled()
  })

  it.each([
    ['Enter', ['7']],
    ['Escape', []],
  ])('adds with the keyboard and returns to the add button (%s)', async (key, added) => {
    const handleAdd = vi.fn().mockResolvedValue(undefined)
    const user = userEvent.setup()
    render(<WinningNumbersRenderer winningNumbers={[]} onAdd={handleAdd} />)

    await user.tab()
    await user.keyboard('{Enter}')
    const input = screen.getByRole('textbox', { name: 'Neue Gewinnzahl' })
    // At once: keys typed right after Enter must not get lost.
    expect(input).toHaveFocus()
    await user.keyboard(`7{${key}}`)

    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Gewinnzahl hinzufügen' })).toHaveFocus()
    )
    expect(handleAdd.mock.calls.map(([n]) => String(n))).toEqual(added)
  })

  it('keeps the focus on the add button when the reloaded list has another number', () => {
    const first = [{ id: 1, number: 5, year: 2024 }]
    const { rerender } = render(<WinningNumbersRenderer winningNumbers={first} onAdd={vi.fn()} />)
    const add = screen.getByRole('button', { name: 'Gewinnzahl hinzufügen' })
    add.focus()

    rerender(
      <WinningNumbersRenderer
        winningNumbers={[...first, { id: 2, number: 7, year: 2024 }]}
        onAdd={vi.fn()}
      />
    )

    expect(add).toHaveFocus()
  })
})
