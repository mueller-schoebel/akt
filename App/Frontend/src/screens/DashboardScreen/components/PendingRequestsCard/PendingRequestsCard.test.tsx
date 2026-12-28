/**
 * PendingRequestsCard.test.tsx
 * Tests for the dashboard's open-requests card (HAP-44)
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { eventBus, EVENTS, consumePendingChangeRequestsView } from '@shared/utils'
import { PendingRequestsCard } from './PendingRequestsCard'

describe('PendingRequestsCard', () => {
  it('shows both counts and requests the filtered draw view on click', () => {
    const listener = vi.fn()
    const unsubscribe = eventBus.on(EVENTS.SHOW_PENDING_CHANGE_REQUESTS, listener)
    render(
      <I18nextProvider i18n={i18n}>
        <PendingRequestsCard pendingChangeRequests={3} pendingContactChanges={1} />
      </I18nextProvider>
    )

    expect(screen.getByText('Offene Änderungsanfragen (Gewinne)')).toBeInTheDocument()
    expect(screen.getByText('3')).toBeInTheDocument()
    expect(screen.getByText('1')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Anfragen anzeigen/ }))

    expect(listener).toHaveBeenCalledTimes(1)
    expect(consumePendingChangeRequestsView()).toBe(true)
    unsubscribe()
  })

  it('hides the shortcut when there are no open change requests', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <PendingRequestsCard pendingChangeRequests={0} pendingContactChanges={0} />
      </I18nextProvider>
    )

    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
