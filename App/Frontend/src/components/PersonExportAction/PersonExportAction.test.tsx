import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { analyticsService } from '@shared/services/analytics'
import { PersonExportAction } from './PersonExportAction'

/**
 * Test wrapper with i18n and the antd App context.
 * @param props - Wrapper props.
 * @param props.children - Rendered tree.
 * @returns Wrapped tree.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

const exportBody = { export: { subject_type: 'customer' }, customer: { id: 7 } }

/**
 * Returns the newest confirm button (earlier tests' closing modals may still be in the DOM).
 * @returns The confirm button element.
 */
function confirmButton() {
  return screen.getAllByRole('button', { name: 'Export herunterladen' }).at(-1)!
}

/**
 * Opens the confirm modal and returns its confirm button.
 * @returns The confirm button element.
 */
async function openConfirm() {
  fireEvent.click(screen.getByRole('button', { name: 'Personenbezogene Daten exportieren (DSGVO)' }))
  await screen.findAllByText('Datenexport für diese Person erstellen?')
  return confirmButton()
}

describe('PersonExportAction', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => 'blob:export')
    URL.revokeObjectURL = vi.fn()
  })

  it('explains what is (not) exported before downloading anything', async () => {
    let requested = false
    server.use(
      http.get('*/api/exports/persons/customers/7', () => {
        requested = true
        return HttpResponse.json(exportBody)
      })
    )
    render(<PersonExportAction kind="customer" personId={7} />, { wrapper: TestWrapper })
    await openConfirm()
    expect(screen.getAllByText(/Gewinnzahlen, Gewinne mit Lieferstatus/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Nicht enthalten: Passwörter, Claim-Secrets/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Ebenfalls nicht enthalten: interne Notizen/).length).toBeGreaterThan(0)
    expect(requested).toBe(false)
  })

  it('downloads the customer export under the server-provided filename after confirming', async () => {
    server.use(
      http.get('*/api/exports/persons/customers/7', () =>
        HttpResponse.json(exportBody, {
          headers: { 'Content-Disposition': 'attachment; filename="customer_7_export_20261019.json"' },
        })
      )
    )
    const clicked: string[] = []
    const realCreate = document.createElement.bind(document)
    vi.spyOn(document, 'createElement').mockImplementation((tag: string) => {
      const el = realCreate(tag)
      if (tag === 'a') el.click = () => clicked.push((el as HTMLAnchorElement).download)
      return el
    })
    render(<PersonExportAction kind="customer" personId={7} />, { wrapper: TestWrapper })
    fireEvent.click(await openConfirm())
    expect(await screen.findByText('Der Datenexport wurde heruntergeladen.')).toBeInTheDocument()
    expect(clicked).toEqual(['customer_7_export_20261019.json'])
    vi.restoreAllMocks()
  })

  it('uses the donor endpoint and donor wording for donors', async () => {
    let hit = false
    server.use(
      http.get('*/api/exports/persons/donors/3', () => {
        hit = true
        return HttpResponse.json({ export: { subject_type: 'donor' } })
      })
    )
    render(<PersonExportAction kind="donor" personId={3} />, { wrapper: TestWrapper })
    fireEvent.click(screen.getByRole('button', { name: 'Personenbezogene Daten exportieren (DSGVO)' }))
    const donorDialogs = (await screen.findAllByText(/alle gespendeten Artikel/)).map((el) => el.parentElement)
    expect(donorDialogs.length).toBeGreaterThan(0)
    donorDialogs.forEach((dialog) => expect(dialog).not.toHaveTextContent(/interne Notizen/))
    fireEvent.click(confirmButton())
    await waitFor(() => expect(hit).toBe(true))
  })

  it('shows the translated error for a backend error code', async () => {
    server.use(
      http.get('*/api/exports/persons/customers/7', () =>
        HttpResponse.json({ error: 'Customer with ID 7 not found', error_code: 'customer.not_found' }, { status: 404 })
      )
    )
    render(<PersonExportAction kind="customer" personId={7} />, { wrapper: TestWrapper })
    fireEvent.click(await openConfirm())
    expect(await screen.findByText('Kunde nicht gefunden.')).toBeInTheDocument()
    expect(screen.queryByText('Customer with ID 7 not found')).not.toBeInTheDocument()
  })

  it('shows the retry hint when rate limited', async () => {
    server.use(
      http.get('*/api/exports/persons/donors/3', () => HttpResponse.json({ error: '10 per 1 minute' }, { status: 429 }))
    )
    render(<PersonExportAction kind="donor" personId={3} />, { wrapper: TestWrapper })
    fireEvent.click(screen.getByRole('button', { name: 'Personenbezogene Daten exportieren (DSGVO)' }))
    await screen.findAllByRole('button', { name: 'Export herunterladen' })
    fireEvent.click(confirmButton())
    expect(await screen.findByText(/eine Minute warten/)).toBeInTheDocument()
  })

  it('reports only the export type, never the person, after a successful download (AT-268)', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    server.use(http.get('*/api/exports/persons/customers/7', () => HttpResponse.json(exportBody)))
    render(<PersonExportAction kind="customer" personId={7} />, { wrapper: TestWrapper })
    fireEvent.click(await openConfirm())
    await waitFor(() => expect(track).toHaveBeenCalledWith('export_used', { export_type: 'person' }))
    expect(track).toHaveBeenCalledTimes(1)
    vi.restoreAllMocks()
  })
})
