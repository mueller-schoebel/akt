import { describe, it, expect, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { I18nextProvider } from 'react-i18next'
import { server } from '@/tests/mswServer'
import i18n from '@shared/i18n/i18n'
import type { Organization } from '@shared/types'
import { XlsxImportOverrideSelect } from './XlsxImportOverrideSelect'

const URL = '*/api/admin/organizations/org-1/xlsx-import'

function renderSelect(override: boolean | null | undefined) {
  const organization: Organization = {
    id: 'org-1',
    name: 'Pilotverein',
    slug: 'pilotverein',
    created_at: '2026-01-01T00:00:00Z',
    deleted_at: null,
    is_demo: false,
    pwa_enabled: false,
    currency: 'EUR',
    xlsx_import_override: override,
  }
  const onSaved = vi.fn()
  render(
    <I18nextProvider i18n={i18n}>
      <App>
        <XlsxImportOverrideSelect organization={organization} onSaved={onSaved} />
      </App>
    </I18nextProvider>
  )
  return onSaved
}

async function choose(option: string) {
  fireEvent.mouseDown(screen.getByRole('combobox', { name: 'Excel-Import für Pilotverein' }))
  fireEvent.click(await screen.findByTitle(option))
}

describe('XlsxImportOverrideSelect', () => {
  it.each([
    [null, 'Standard'],
    [undefined, 'Standard'],
    [true, 'An'],
    [false, 'Aus'],
  ])('shows override %s as "%s"', (override, label) => {
    renderSelect(override)
    expect(screen.getByText(label)).toBeInTheDocument()
  })

  it.each([
    [null, 'An', true],
    [null, 'Aus', false],
    [true, 'Standard', null],
  ])('from %s, choosing "%s" sends %s and reports success', async (from, option, sent) => {
    let body: unknown
    server.use(
      http.put(URL, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json({ xlsx_import_override: sent })
      })
    )
    const onSaved = renderSelect(from)

    await choose(option)

    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1))
    expect(body).toEqual({ enabled: sent })
    expect(
      await screen.findByText('Excel-Import-Einstellung der Organisation gespeichert')
    ).toBeInTheDocument()
  })

  it('shows the translated error and keeps the old value when saving fails', async () => {
    server.use(
      http.put(URL, () =>
        HttpResponse.json(
          { message: 'raw backend text', error_code: 'organization.not_found' },
          { status: 404 }
        )
      )
    )
    const onSaved = renderSelect(null)

    await choose('An')

    expect(await screen.findByText('Organisation nicht gefunden.')).toBeInTheDocument()
    expect(onSaved).not.toHaveBeenCalled()
    expect(screen.queryByText('raw backend text')).not.toBeInTheDocument()
    const combobox = screen.getByRole('combobox', { name: 'Excel-Import für Pilotverein' })
    expect(combobox.closest('.ant-select')).toHaveTextContent('Standard')
    expect(combobox).toBeEnabled()
  })
})
