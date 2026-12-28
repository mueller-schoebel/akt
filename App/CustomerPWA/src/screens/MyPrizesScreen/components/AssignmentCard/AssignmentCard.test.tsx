/**
 * AssignmentCard tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../../../i18n/i18n'
import { AssignmentCard } from './AssignmentCard'
import type { Assignment, DeliveryMethod } from '../../../../services/myPrizesService'

const baseAssignment: Assignment = {
  id: 1,
  status: 'offen',
  deliveryMethod: 'Versand',
  pendingChangeRequest: null,
  itemName: 'Adventskranz',
  donorName: null,
  winningNumber: 7,
  year: 2026,
  address: { street: null, city: null, postalCode: null },
}

const pendingRequest = {
  deliveryMethod: 'Abholung',
  street: null,
  city: null,
  postalCode: null,
  requestedAt: '2026-08-24T12:00:00+00:00',
}

const deliveryMethods: DeliveryMethod[] = [
  { id: 1, name: 'Versand', isDefault: true },
  { id: 2, name: 'Abholung', isDefault: true },
]

function renderCard(
  assignment: Assignment,
  onSave = vi.fn().mockResolvedValue(undefined),
  onWithdraw = vi.fn().mockResolvedValue(undefined)
) {
  render(
    <I18nextProvider i18n={i18n}>
      <AssignmentCard
        assignment={assignment}
        deliveryMethods={deliveryMethods}
        onSave={onSave}
        onWithdraw={onWithdraw}
      />
    </I18nextProvider>
  )
  return { onSave, onWithdraw }
}

describe('AssignmentCard', () => {
  it('renders the item name, status, and current delivery method', () => {
    renderCard(baseAssignment)

    expect(screen.getByText('Adventskranz')).toBeInTheDocument()
    expect(screen.getByText('In Bearbeitung')).toBeInTheDocument()
    expect(screen.getByRole('combobox')).toHaveValue('Versand')
  })

  it('shows no save action until a different method is selected', () => {
    renderCard(baseAssignment)

    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('saves directly while "offen" once the save button is clicked', () => {
    const { onSave } = renderCard(baseAssignment)

    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'Abholung' } })
    fireEvent.click(screen.getByRole('button', { name: 'Versandart speichern' }))

    expect(onSave).toHaveBeenCalledWith(1, 'Abholung')
  })

  it('reverts the selection if the save fails', async () => {
    renderCard(baseAssignment, vi.fn().mockRejectedValue(new Error('boom')))

    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'Abholung' } })
    fireEvent.click(screen.getByRole('button', { name: 'Versandart speichern' }))

    await waitFor(() => {
      expect(screen.getByRole('combobox')).toHaveValue('Versand')
    })
  })

  it('asks for confirmation before requesting a change once processing started', () => {
    const { onSave } = renderCard({ ...baseAssignment, status: 'problem' })

    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'Abholung' } })
    fireEvent.click(screen.getByRole('button', { name: 'Änderung beantragen' }))

    expect(onSave).not.toHaveBeenCalled()
    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveTextContent('„Versand“ zu „Abholung“')

    fireEvent.click(screen.getAllByRole('button', { name: 'Änderung beantragen' }).at(-1)!)

    expect(onSave).toHaveBeenCalledWith(1, 'Abholung')
  })

  it('locks the selector for a delivered prize', () => {
    renderCard({ ...baseAssignment, status: 'verteilt' })

    expect(screen.getByRole('combobox')).toBeDisabled()
    expect(
      screen.getByText(
        'Dieser Gewinn wurde bereits zugestellt – die Versandart kann nicht mehr geändert werden.'
      )
    ).toBeInTheDocument()
  })

  it('shows the pending request, locks the selector, and lets it be withdrawn', () => {
    const { onWithdraw } = renderCard({
      ...baseAssignment,
      status: 'problem',
      pendingChangeRequest: pendingRequest,
    })

    expect(screen.getByRole('status')).toHaveTextContent('Versandart: Versand → Abholung')
    expect(screen.getByRole('combobox')).toBeDisabled()

    fireEvent.click(screen.getByRole('button', { name: 'Anfrage zurückziehen' }))

    expect(onWithdraw).toHaveBeenCalledWith(1)
  })

  it('does not show a pending-review notice when there is no unresolved request', () => {
    renderCard(baseAssignment)

    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('shows the actual delivery method as its own option when it is not in the fetched list', () => {
    renderCard({ ...baseAssignment, deliveryMethod: 'DHL Express' })

    // Without the fix, the browser would show "Versand" selected here while
    // the assignment's real delivery method is "DHL Express" — a silent
    // mismatch between what's displayed and the actual state.
    expect(screen.getByRole('combobox')).toHaveValue('DHL Express')
  })
})
