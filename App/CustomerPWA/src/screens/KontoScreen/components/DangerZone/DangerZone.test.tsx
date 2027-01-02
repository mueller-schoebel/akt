/**
 * DangerZone tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../../../tests/mswServer'
import i18n from '../../../../i18n/i18n'
import { DangerZone } from './DangerZone'

function renderWithI18n(onAccountDeleted = vi.fn()) {
  render(
    <I18nextProvider i18n={i18n}>
      <DangerZone orgSlug="mein-verein" accessToken="my-token" onAccountDeleted={onAccountDeleted} />
    </I18nextProvider>
  )
  return { onAccountDeleted }
}

describe('DangerZone', () => {
  it('deletes the org data and shows the deleted message on confirm', async () => {
    server.use(
      http.delete(
        '*/api/public/customer-portal/account/account/org-data/mein-verein',
        () => HttpResponse.json({ deleted: true, anonymized: false, account_deleted: false })
      )
    )

    const { onAccountDeleted } = renderWithI18n()
    fireEvent.click(screen.getByRole('button', { name: 'Meine Daten in dieser Veranstaltung löschen' }))
    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Endgültig löschen' }))

    await waitFor(() => {
      expect(
        screen.getByText('Deine Daten in dieser Veranstaltung wurden gelöscht.')
      ).toBeInTheDocument()
    })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(onAccountDeleted).not.toHaveBeenCalled()
  })

  it('calls onAccountDeleted when the login went with its last organization', async () => {
    server.use(
      http.delete('*/api/public/customer-portal/account/account/org-data/mein-verein', () =>
        HttpResponse.json({ deleted: true, anonymized: false, account_deleted: true })
      )
    )

    const { onAccountDeleted } = renderWithI18n()
    fireEvent.click(screen.getByRole('button', { name: 'Meine Daten in dieser Veranstaltung löschen' }))
    await waitFor(() => screen.getByRole('dialog'))
    expect(screen.getByText(/bei keiner anderen Veranstaltung/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Endgültig löschen' }))

    await waitFor(() => {
      expect(onAccountDeleted).toHaveBeenCalledExactlyOnceWith('deleted')
    })
  })

  it('shows the anonymized message when a draw has taken place for one of the numbers', async () => {
    server.use(
      http.delete(
        '*/api/public/customer-portal/account/account/org-data/mein-verein',
        () => HttpResponse.json({ deleted: false, anonymized: true, account_deleted: false })
      )
    )

    renderWithI18n()
    fireEvent.click(screen.getByRole('button', { name: 'Meine Daten in dieser Veranstaltung löschen' }))
    await waitFor(() => screen.getByRole('dialog'))

    fireEvent.click(screen.getByRole('button', { name: 'Endgültig löschen' }))

    await waitFor(() => {
      expect(
        screen.getByText(
          'Deine persönlichen Daten wurden anonymisiert, da für eine deiner Nummern bereits eine Auslosung stattgefunden hat.'
        )
      ).toBeInTheDocument()
    })
  })

  it('shows a translated error and keeps the dialog open on org-data delete failure', async () => {
    server.use(
      http.delete(
        '*/api/public/customer-portal/account/account/org-data/mein-verein',
        () => HttpResponse.json({ error_code: 'customer_account.release_pending' }, { status: 409 })
      )
    )

    renderWithI18n()
    fireEvent.click(screen.getByRole('button', { name: 'Meine Daten in dieser Veranstaltung löschen' }))
    await waitFor(() => screen.getByRole('dialog'))

    fireEvent.click(screen.getByRole('button', { name: 'Endgültig löschen' }))

    await waitFor(() => {
      expect(
        screen.getByText('Deine Daten in dieser Veranstaltung wurden gelöscht oder anonymisiert, dein Konto konnte aber noch nicht abschließend geprüft werden. Bitte wiederhole die Löschung später.')
      ).toBeInTheDocument()
    })
  })

  it('cancels the org-data confirm dialog without calling the API', async () => {
    let called = false
    server.use(
      http.delete('*/api/public/customer-portal/account/account/org-data/mein-verein', () => {
        called = true
        return HttpResponse.json({ deleted: true, anonymized: false, account_deleted: false })
      })
    )

    renderWithI18n()
    fireEvent.click(screen.getByRole('button', { name: 'Meine Daten in dieser Veranstaltung löschen' }))
    await waitFor(() => screen.getByRole('dialog'))

    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(called).toBe(false)
  })

  it('deletes the account and calls onAccountDeleted on confirm', async () => {
    server.use(
      http.delete('*/api/public/customer-portal/account/account', () =>
        HttpResponse.json(null, { status: 204 })
      )
    )

    const { onAccountDeleted } = renderWithI18n()
    fireEvent.click(screen.getByRole('button', { name: 'Konto endgültig löschen' }))
    await waitFor(() => screen.getByRole('dialog'))

    fireEvent.click(screen.getByRole('button', { name: 'Konto löschen' }))

    await waitFor(() => {
      expect(onAccountDeleted).toHaveBeenCalledTimes(1)
    })
  })

  it('shows a translated error and does not call onAccountDeleted on account delete failure', async () => {
    server.use(
      http.delete('*/api/public/customer-portal/account/account', () =>
        HttpResponse.json({ error_code: 'unknown' }, { status: 500 })
      )
    )

    const { onAccountDeleted } = renderWithI18n()
    fireEvent.click(screen.getByRole('button', { name: 'Konto endgültig löschen' }))
    await waitFor(() => screen.getByRole('dialog'))

    fireEvent.click(screen.getByRole('button', { name: 'Konto löschen' }))

    await waitFor(() => {
      expect(
        screen.getByText('Etwas ist schiefgelaufen. Bitte versuche es später erneut.')
      ).toBeInTheDocument()
    })
    expect(onAccountDeleted).not.toHaveBeenCalled()
  })
})
