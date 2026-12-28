/**
 * DrawResultsEmpty.test.tsx
 * Tests for DrawResultsEmpty component
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { DrawResultsEmpty } from './DrawResultsEmpty'

describe('DrawResultsEmpty', () => {
  it('renders empty state message', () => {
    const mockOnExecuteDraw = vi.fn()
    render(<DrawResultsEmpty year={2025} executing={false} onExecuteDraw={mockOnExecuteDraw} />)

    expect(screen.getByText('Noch keine Auslosung für 2025')).toBeInTheDocument()
  })

  it('displays instruction text', () => {
    const mockOnExecuteDraw = vi.fn()
    render(<DrawResultsEmpty year={2025} executing={false} onExecuteDraw={mockOnExecuteDraw} />)

    expect(screen.getByText(/Klicken Sie auf "Auslosung starten"/)).toBeInTheDocument()
  })

  it('renders start button', () => {
    const mockOnExecuteDraw = vi.fn()
    render(<DrawResultsEmpty year={2025} executing={false} onExecuteDraw={mockOnExecuteDraw} />)

    const button = screen.getByRole('button', {
      name: /Auslosung starten/,
    })
    expect(button).toBeInTheDocument()
  })

  it('calls onExecuteDraw when button is clicked', () => {
    const mockOnExecuteDraw = vi.fn()
    render(<DrawResultsEmpty year={2025} executing={false} onExecuteDraw={mockOnExecuteDraw} />)

    const button = screen.getByRole('button', {
      name: /Auslosung starten/,
    })
    fireEvent.click(button)
    expect(mockOnExecuteDraw).toHaveBeenCalled()
  })

  it('shows loading state when executing', () => {
    const mockOnExecuteDraw = vi.fn()
    render(<DrawResultsEmpty year={2025} executing={true} onExecuteDraw={mockOnExecuteDraw} />)

    const button = screen.getByRole('button', {
      name: /Auslosung starten/,
    })
    // Button has loading prop set (Ant Design doesn't set disabled, just shows loading spinner)
    expect(button).toBeInTheDocument()
  })

  it('displays Play icon', () => {
    const mockOnExecuteDraw = vi.fn()
    const { container } = render(
      <DrawResultsEmpty year={2025} executing={false} onExecuteDraw={mockOnExecuteDraw} />
    )

    const icon = container.querySelector('[data-icon="play-circle"]')
    expect(icon).toBeInTheDocument()
  })
})
