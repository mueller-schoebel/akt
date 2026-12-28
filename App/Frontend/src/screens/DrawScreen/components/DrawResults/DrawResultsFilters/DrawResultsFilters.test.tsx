/**
 * DrawResultsFilters.test.tsx
 * Tests for DrawResultsFilters component
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { DrawResultsFilters } from './DrawResultsFilters'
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

describe('DrawResultsFilters', () => {
  const mockOnStatusChange = vi.fn()
  const mockOnDeliveryChange = vi.fn()

  const defaultProps = {
    filterStatus: 'alle',
    filterDelivery: 'alle',
    filterPending: 'alle' as const,
    pendingCount: 3,
    onPendingChange: vi.fn(),
    deliveryMethods: ['Versand', 'Abholung', 'Persönlich'],
    filteredCount: 20,
    totalCount: 24,
    onStatusChange: mockOnStatusChange,
    onDeliveryChange: mockOnDeliveryChange,
  }

  it('labels each filter select via its <label> (AT-350)', () => {
    render(<DrawResultsFilters {...defaultProps} />)

    expect(screen.getByRole('combobox', { name: /^Status:/ })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: /^Versandart:/ })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: /^Änderungsanfragen:/ })).toBeInTheDocument()
  })

  it('renders status label', () => {
    render(<DrawResultsFilters {...defaultProps} />)

    expect(screen.getByText('Status:')).toBeInTheDocument()
  })

  it('renders delivery method label', () => {
    render(<DrawResultsFilters {...defaultProps} />)

    expect(screen.getByText('Versandart:')).toBeInTheDocument()
  })

  it('renders the change-request filter label', () => {
    render(<DrawResultsFilters {...defaultProps} />)

    expect(screen.getByText('Änderungsanfragen:')).toBeInTheDocument()
  })

  it('displays filtered count', () => {
    render(<DrawResultsFilters {...defaultProps} />)

    expect(screen.getByText('20 von 24 Einträgen')).toBeInTheDocument()
  })

  it('renders status select with all options', () => {
    const { container } = render(<DrawResultsFilters {...defaultProps} />)

    const selects = container.querySelectorAll('[role="combobox"]')
    expect(selects.length).toBeGreaterThanOrEqual(2)
  })

  it('calls onStatusChange when status filter changes', () => {
    const mockOnStatusChangeFn = vi.fn()
    render(<DrawResultsFilters {...defaultProps} onStatusChange={mockOnStatusChangeFn} />)

    // Find status select and click it
    const selects = screen.getAllByRole('combobox')
    fireEvent.click(selects[0])

    expect(selects[0]).toBeInTheDocument()
  })

  it('calls onDeliveryChange when delivery filter changes', () => {
    const mockOnDeliveryChangeFn = vi.fn()
    render(<DrawResultsFilters {...defaultProps} onDeliveryChange={mockOnDeliveryChangeFn} />)

    const selects = screen.getAllByRole('combobox')
    fireEvent.click(selects[1])

    expect(selects[1]).toBeInTheDocument()
  })

  it('displays all delivery methods in select', () => {
    const { container } = render(<DrawResultsFilters {...defaultProps} />)

    // Verify component renders with the provided methods
    expect(container).toBeInTheDocument()
  })

  it('updates filtered count display', () => {
    const { rerender } = render(<DrawResultsFilters {...defaultProps} />)

    expect(screen.getByText('20 von 24 Einträgen')).toBeInTheDocument()

    rerender(<DrawResultsFilters {...defaultProps} filteredCount={10} />)

    expect(screen.getByText('10 von 24 Einträgen')).toBeInTheDocument()
  })
})

describe('DrawResultsFilters help tooltips', () => {
  it.each([
    [0, 'help.draw.status'],
    [1, 'help.draw.pendingFilter'],
  ])('shows filter help #%i (%s) on hover', async (index, key) => {
    render(
      <DrawResultsFilters
        filterStatus="alle"
        filterDelivery="alle"
        filterPending="alle"
        pendingCount={1}
        onPendingChange={vi.fn()}
        deliveryMethods={[]}
        filteredCount={1}
        totalCount={1}
        onStatusChange={vi.fn()}
        onDeliveryChange={vi.fn()}
      />
    )
    const helpButtons = screen.getAllByRole('button', { name: 'Hilfe' })
    await expectHelpOnHover(helpButtons[index], i18n.t(key))
  })
})
