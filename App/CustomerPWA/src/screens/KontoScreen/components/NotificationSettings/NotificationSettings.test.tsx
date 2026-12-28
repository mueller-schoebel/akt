/**
 * NotificationSettings tests.
 */

import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../../../tests/mswServer'
import i18n from '../../../../i18n/i18n'
import { NotificationSettings } from './NotificationSettings'

const URL = '*/api/public/customer-portal/account/notification-preferences'
const WIN_LABEL = 'Benachrichtigung bei Gewinn'
const DOOR_LABEL = 'Benachrichtigung bei neuem Türchen'

function renderWithI18n() {
  return render(
    <I18nextProvider i18n={i18n}>
      <NotificationSettings accessToken="my-token" />
    </I18nextProvider>
  )
}

function mockGet(win: boolean, doorOpen: boolean) {
  return http.get(URL, () =>
    HttpResponse.json({ notify_on_win: win, notify_on_door_open: doorOpen })
  )
}

describe('NotificationSettings', () => {
  it('shows the loading placeholder before the initial GET resolves', () => {
    server.use(
      http.get(URL, () => new Promise(() => {})) // never resolves
    )

    renderWithI18n()

    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('renders one toggle per notification type reflecting the loaded preferences', async () => {
    server.use(mockGet(true, false))

    renderWithI18n()

    await waitFor(() => {
      expect(screen.getByRole('checkbox', { name: WIN_LABEL })).toBeChecked()
    })
    expect(screen.getByRole('checkbox', { name: DOOR_LABEL })).not.toBeChecked()
    expect(
      screen.getByText('Benachrichtigungen werden jeden Morgen ab 9 Uhr verschickt.')
    ).toBeInTheDocument()
  })

  it('saves only the toggled type and shows a confirmation', async () => {
    let capturedBody: unknown
    server.use(
      mockGet(true, false),
      http.put(URL, async ({ request }) => {
        capturedBody = await request.json()
        return HttpResponse.json({ notify_on_win: true, notify_on_door_open: true })
      })
    )

    renderWithI18n()
    await waitFor(() => expect(screen.getByRole('checkbox', { name: WIN_LABEL })).toBeChecked())

    fireEvent.click(screen.getByRole('checkbox', { name: DOOR_LABEL }))

    await waitFor(() => {
      expect(screen.getByText('Deine Einstellung wurde gespeichert.')).toBeInTheDocument()
    })
    expect(screen.getByRole('checkbox', { name: DOOR_LABEL })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: WIN_LABEL })).toBeChecked()
    expect(capturedBody).toEqual({ notify_on_door_open: true })
  })

  it('saves the win toggle independently', async () => {
    let capturedBody: unknown
    server.use(
      mockGet(true, true),
      http.put(URL, async ({ request }) => {
        capturedBody = await request.json()
        return HttpResponse.json({ notify_on_win: false, notify_on_door_open: true })
      })
    )

    renderWithI18n()
    await waitFor(() => expect(screen.getByRole('checkbox', { name: WIN_LABEL })).toBeChecked())

    fireEvent.click(screen.getByRole('checkbox', { name: WIN_LABEL }))

    await waitFor(() => {
      expect(screen.getByText('Deine Einstellung wurde gespeichert.')).toBeInTheDocument()
    })
    expect(screen.getByRole('checkbox', { name: WIN_LABEL })).not.toBeChecked()
    expect(capturedBody).toEqual({ notify_on_win: false })
  })

  it('reverts the toggle and shows a translated error when saving fails', async () => {
    server.use(
      mockGet(true, false),
      http.put(URL, () =>
        HttpResponse.json({ error_code: 'customer_account.not_found' }, { status: 404 })
      )
    )

    renderWithI18n()
    await waitFor(() => expect(screen.getByRole('checkbox', { name: WIN_LABEL })).toBeChecked())

    fireEvent.click(screen.getByRole('checkbox', { name: DOOR_LABEL }))

    await waitFor(() => {
      expect(screen.getByText('Dein Konto wurde nicht gefunden.')).toBeInTheDocument()
    })
    expect(screen.getByRole('checkbox', { name: DOOR_LABEL })).not.toBeChecked()
  })

  it('shows a generic translated error when the initial GET fails', async () => {
    server.use(
      http.get(URL, () => HttpResponse.json({ error_code: 'unknown' }, { status: 500 }))
    )

    renderWithI18n()

    await waitFor(() => {
      expect(
        screen.getByText('Etwas ist schiefgelaufen. Bitte versuche es später erneut.')
      ).toBeInTheDocument()
    })
  })
})
