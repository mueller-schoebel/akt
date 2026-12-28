/**
 * PendingChangeSummary.test.tsx
 * Tests for the change-request summary tags in the draw results table (HAP-44)
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import type { DrawAssignment } from '@shared/types/draw'
import { PendingChangeSummary } from './PendingChangeSummary'

const baseAssignment: DrawAssignment = {
  id: 1,
  item_id: 1,
  item_name: 'Test Item',
  item_value: 50,
  winning_number: 1001,
  customer_id: 1,
  customer_name: 'John Doe',
  customer_address: '123 Main St',
  day: 1,
  status: 'problem',
  delivery_method: 'Versand',
  notes: null,
  block_id: null,
  pending_change_request: null,
  address_snapshot: null,
}

describe('PendingChangeSummary', () => {
  it('renders nothing without an open request', () => {
    const { container } = render(<PendingChangeSummary record={baseAssignment} t={i18n.t} />)

    expect(container).toBeEmptyDOMElement()
  })

  it('shows the requested delivery method as current → requested', () => {
    render(
      <PendingChangeSummary
        record={{
          ...baseAssignment,
          pending_change_request: {
            delivery_method: 'Abholung',
            street: null,
            city: null,
            postal_code: null,
            requested_at: '2026-09-01T10:00:00+00:00',
          },
        }}
        t={i18n.t}
      />
    )

    expect(screen.getByText('Versand → Abholung')).toBeInTheDocument()
    expect(screen.queryByText(/Neue Adresse/)).not.toBeInTheDocument()
  })

  it('shows a requested address change', () => {
    render(
      <PendingChangeSummary
        record={{
          ...baseAssignment,
          pending_change_request: {
            delivery_method: null,
            street: 'Hauptstr. 1',
            city: 'Berlin',
            postal_code: '10115',
            requested_at: '2026-09-01T10:00:00+00:00',
          },
        }}
        t={i18n.t}
      />
    )

    expect(screen.getByText('Neue Adresse: Hauptstr. 1, 10115 Berlin')).toBeInTheDocument()
  })
})
