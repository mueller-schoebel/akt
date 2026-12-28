/**
 * PendingChangeRequestsAlert.test.tsx
 * Tests for the open-change-requests banner above the draw results (HAP-44)
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { PendingChangeRequestsAlert } from './PendingChangeRequestsAlert'

describe('PendingChangeRequestsAlert', () => {
  it('renders nothing when there are no open requests', () => {
    const { container } = render(
      <PendingChangeRequestsAlert count={0} filterActive={false} onShow={vi.fn()} t={i18n.t} />
    )

    expect(container).toBeEmptyDOMElement()
  })

  it('shows the count and filters on click', () => {
    const onShow = vi.fn()
    render(<PendingChangeRequestsAlert count={2} filterActive={false} onShow={onShow} t={i18n.t} />)

    expect(screen.getByText('Offene Änderungsanfragen von Gewinnern: 2')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Anzeigen' }))

    expect(onShow).toHaveBeenCalledTimes(1)
  })

  it('hides the button once the filter is active', () => {
    render(<PendingChangeRequestsAlert count={1} filterActive onShow={vi.fn()} t={i18n.t} />)

    expect(screen.getByText('Offene Änderungsanfragen von Gewinnern: 1')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
