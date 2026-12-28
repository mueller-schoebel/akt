/**
 * PendingContactChangeActions Component Tests
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { PendingContactChangeActions } from './PendingContactChangeActions'

const pending = {
  first_name: 'Grace',
  last_name: 'Hopper',
  street: 'Navy Yard 1',
  city: 'Arlington',
  postal_code: '22202',
  requested_at: '2026-08-31T12:00:00Z',
}

describe('PendingContactChangeActions', () => {
  it('shows the proposed values in the accept tooltip on hover', async () => {
    render(
      <PendingContactChangeActions
        pending={pending}
        acceptLabel="Accept"
        rejectLabel="Reject"
        onAccept={vi.fn()}
        onReject={vi.fn()}
      />
    )

    fireEvent.mouseOver(screen.getByRole('button', { name: 'Accept' }))

    expect(await screen.findByText('Grace Hopper')).toBeInTheDocument()
    expect(screen.getByText('Navy Yard 1')).toBeInTheDocument()
    expect(screen.getByText('22202 Arlington')).toBeInTheDocument()
  })

  it('calls onAccept and onReject when clicked', () => {
    const onAccept = vi.fn()
    const onReject = vi.fn()
    render(
      <PendingContactChangeActions
        pending={pending}
        acceptLabel="Accept"
        rejectLabel="Reject"
        onAccept={onAccept}
        onReject={onReject}
      />
    )

    fireEvent.click(screen.getByRole('button', { name: 'Accept' }))
    fireEvent.click(screen.getByRole('button', { name: 'Reject' }))

    expect(onAccept).toHaveBeenCalledTimes(1)
    expect(onReject).toHaveBeenCalledTimes(1)
  })
})
