/**
 * PendingChangeActions.test.tsx
 * Tests for the accept/reject actions on a pending assignment change (HAP-24)
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import type { DrawAssignment } from '@shared/types/draw'
import { PendingChangeActions } from './PendingChangeActions'
import userEvent from '@testing-library/user-event'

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
  status: 'verteilt',
  delivery_method: 'Versand',
  notes: null,
  block_id: null,
  pending_change_request: null,
  address_snapshot: null,
}

describe('PendingChangeActions', () => {
  it('renders nothing when there is no pending change', () => {
    const { container } = render(
      <PendingChangeActions record={baseAssignment} onAccept={vi.fn()} onReject={vi.fn()} />
    )

    expect(container).toBeEmptyDOMElement()
  })

  it('renders accept/reject buttons when there is a pending change', () => {
    render(
      <PendingChangeActions
        record={{
          ...baseAssignment,
          pending_change_request: {
            delivery_method: 'Abholung',
            street: null,
            city: null,
            postal_code: null,
            requested_at: '2026-08-24T12:00:00+00:00',
          },
        }}
        onAccept={vi.fn()}
        onReject={vi.fn()}
      />
    )

    expect(screen.getAllByRole('button')).toHaveLength(2)
  })

  it('calls onAccept with the assignment id', () => {
    const onAccept = vi.fn()
    render(
      <PendingChangeActions
        record={{
          ...baseAssignment,
          pending_change_request: {
            delivery_method: 'Abholung',
            street: null,
            city: null,
            postal_code: null,
            requested_at: '2026-08-24T12:00:00+00:00',
          },
        }}
        onAccept={onAccept}
        onReject={vi.fn()}
      />
    )

    fireEvent.click(screen.getAllByRole('button')[0])

    expect(onAccept).toHaveBeenCalledWith(1)
  })

  it('calls onReject with the assignment id', () => {
    const onReject = vi.fn()
    render(
      <PendingChangeActions
        record={{
          ...baseAssignment,
          pending_change_request: {
            delivery_method: 'Abholung',
            street: null,
            city: null,
            postal_code: null,
            requested_at: '2026-08-24T12:00:00+00:00',
          },
        }}
        onAccept={vi.fn()}
        onReject={onReject}
      />
    )

    fireEvent.click(screen.getAllByRole('button')[1])

    expect(onReject).toHaveBeenCalledWith(1)
  })
})

describe('PendingChangeActions help tooltips', () => {
  it.each(['help.draw.acceptChange', 'help.draw.rejectChange'])(
    'labels the icon-only button and explains it on hover (%s)',
    async (key) => {
      render(
        <PendingChangeActions
          record={{
            ...baseAssignment,
            pending_change_request: {
              delivery_method: 'Abholung',
              street: null,
              city: null,
              postal_code: null,
              requested_at: '2026-08-24T12:00:00+00:00',
            },
          }}
          onAccept={vi.fn()}
          onReject={vi.fn()}
        />
      )
      await expectHelpOnHover(screen.getByRole('button', { name: i18n.t(key) }), i18n.t(key))
    }
  )
})
