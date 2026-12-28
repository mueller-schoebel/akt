/**
 * OrgLookupForm tests.
 */

import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../../../tests/mswServer'
import i18n from '../../../../i18n/i18n'
import { OrgLookupForm } from './OrgLookupForm'

function renderForm() {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<OrgLookupForm />} />
          <Route path="/kunde/:orgSlug" element={<div>Calendar Screen</div>} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('OrgLookupForm', () => {
  it('navigates to the org calendar when the entered slug resolves', async () => {
    server.use(
      http.get('*/api/public/customer-portal/organization/falken04', () =>
        HttpResponse.json({ name: 'Sportverein Falken 04', slug: 'falken04' })
      )
    )

    renderForm()

    fireEvent.change(screen.getByLabelText(/Kennst du den Namen deiner Org/i), {
      target: { value: 'falken04' },
    })
    fireEvent.click(screen.getByRole('button', { name: "Los geht's" }))

    await waitFor(() => {
      expect(screen.getByText('Calendar Screen')).toBeInTheDocument()
    })
  })

  it('trims surrounding whitespace before looking the slug up', async () => {
    let requestedUrl = ''
    server.use(
      http.get('*/api/public/customer-portal/organization/falken04', ({ request }) => {
        requestedUrl = request.url
        return HttpResponse.json({ name: 'Sportverein Falken 04', slug: 'falken04' })
      })
    )

    renderForm()

    fireEvent.change(screen.getByLabelText(/Kennst du den Namen deiner Org/i), {
      target: { value: '  falken04  ' },
    })
    fireEvent.click(screen.getByRole('button', { name: "Los geht's" }))

    await waitFor(() => {
      expect(requestedUrl).toContain('/organization/falken04')
    })
  })

  it('shows a translated error, never the raw backend message, for an unknown slug', async () => {
    server.use(
      http.get('*/api/public/customer-portal/organization/nope', () =>
        HttpResponse.json(
          { error_code: 'organization.not_found', message: 'raw backend message' },
          { status: 404 }
        )
      )
    )

    renderForm()

    fireEvent.change(screen.getByLabelText(/Kennst du den Namen deiner Org/i), {
      target: { value: 'nope' },
    })
    fireEvent.click(screen.getByRole('button', { name: "Los geht's" }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Diese Veranstaltung wurde nicht gefunden.'
      )
    })
    expect(screen.queryByText(/raw backend message/)).not.toBeInTheDocument()
  })

  it('does not submit an empty or whitespace-only slug', () => {
    renderForm()

    fireEvent.click(screen.getByRole('button', { name: "Los geht's" }))

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
