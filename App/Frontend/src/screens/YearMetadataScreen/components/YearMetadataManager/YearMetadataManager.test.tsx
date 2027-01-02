import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen, waitFor, act } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { App } from 'antd'
import { server } from '@/tests/mswServer'
import { StaticAuthProvider } from '@/tests/staticAuth'
import { YearProvider } from '@shared/context'
import { YearMetadataManager } from './YearMetadataManager'
import { yearMetadataService } from '@shared/services/yearMetadata'

const METADATA = {
  id: 1,
  year: 2025,
  highest_ticket_number: 20,
  max_double_winners: 3,
  max_triple_winners: 1,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
}
const METADATA_URL = '*/api/years/:year/metadata'

/** Renders the manager and waits until loading has finished. */
async function renderManager() {
  render(
    <App>
      <StaticAuthProvider>
        <YearProvider>
          <YearMetadataManager />
        </YearProvider>
      </StaticAuthProvider>
    </App>
  )
  await waitFor(() => {
    expect(screen.getByText(/Jahres-Metadaten \d{4}/)).toBeInTheDocument()
    expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
  })
}

describe('YearMetadataManager', () => {
  beforeEach(() => {
    server.use(
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.get(METADATA_URL, () => HttpResponse.json(METADATA))
    )
  })

  it('shows a load error with retry instead of an empty form', async () => {
    let fail = true
    server.use(
      http.get(METADATA_URL, () =>
        fail ? new HttpResponse(null, { status: 500 }) : HttpResponse.json(METADATA)
      )
    )
    await renderManager()

    expect(screen.getByRole('alert')).toHaveTextContent(/konnten nicht geladen werden/)
    expect(screen.queryByRole('spinbutton')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Erstellen/ })).not.toBeInTheDocument()

    fail = false
    await userEvent.click(screen.getByRole('button', { name: 'Erneut versuchen' }))

    expect(await screen.findByRole('button', { name: /Aktualisieren/ })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.getAllByRole('spinbutton')[0]).toHaveValue('20')
  })

  it('offers to create the settings of a year that has none', async () => {
    server.use(http.get(METADATA_URL, () => new HttpResponse(null, { status: 404 })))
    await renderManager()

    expect(screen.getByRole('button', { name: /Erstellen/ })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows at the field why the highest number is refused', async () => {
    server.use(
      http.put(METADATA_URL, () =>
        HttpResponse.json(
          {
            error_code: 'year_metadata.highest_below_existing',
            message: 'raw backend message',
            fields: { highest_ticket_number: 'raw', highest_existing_number: '20' },
          },
          { status: 400 }
        )
      )
    )
    await renderManager()

    const field = screen.getAllByRole('spinbutton')[0]!
    await userEvent.clear(field)
    await userEvent.type(field, '5')
    await userEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))

    const reason = await screen.findByText(/mindestens 20/)
    expect(reason.closest('.ant-form-item')).toContainElement(field)
    expect(screen.queryByText(/raw/)).not.toBeInTheDocument()
  })

  it('has no reset button', async () => {
    await renderManager()

    expect(screen.getByRole('button', { name: /Aktualisieren/ })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Zurücksetzen' })).not.toBeInTheDocument()
  })
})

describe('YearMetadataManager double submit (#265)', () => {
  it('creates the settings once on a double click', async () => {
    server.use(
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.get(METADATA_URL, () => new HttpResponse(null, { status: 404 }))
    )
    const create = vi.spyOn(yearMetadataService, 'createMetadata')
    await renderManager()
    const button = screen.getByRole('button', { name: /Erstellen/ })

    create.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(create).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(create).toHaveBeenCalledTimes(1)
  })
})
