import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { analyticsService } from '@shared/services/analytics'
import ExportButton from './ExportButton'

describe('ExportButton usability tracking (AT-268)', () => {
  let track: ReturnType<typeof vi.spyOn>

  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => 'blob:export')
    URL.revokeObjectURL = vi.fn()
    track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
  })
  afterEach(() => vi.restoreAllMocks())

  const renderButton = () =>
    render(
      <App>
        <ExportButton year={2026} />
      </App>
    )

  it('reports the ZIP download by export type only', async () => {
    renderButton()
    fireEvent.click(screen.getByRole('button', { name: /Herunterladen|Download/i }))
    await waitFor(() => expect(track).toHaveBeenCalledWith('export_used', { export_type: 'zip' }))
    expect(JSON.stringify(track.mock.calls)).not.toContain('2026')
  })

  it('reports when the export menu is opened', async () => {
    renderButton()
    fireEvent.click(screen.getByRole('button', { name: /Weitere Exporte/ }))
    await waitFor(() => expect(track).toHaveBeenCalledWith('export_menu_opened'))
  })

  it('explains the export menu toggle with a help tooltip (AT-299)', async () => {
    renderButton()
    fireEvent.mouseEnter(screen.getByRole('button', { name: /Weitere Exporte/ }))
    expect(await screen.findByRole('tooltip')).toHaveTextContent(/einzelne Berichte/)
  })
})

describe('ExportButton error messages', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => 'blob:export')
    URL.revokeObjectURL = vi.fn()
  })

  const rateLimited = () =>
    HttpResponse.json({ error: 'Too many attempts', error_code: 'auth.rate_limited' }, { status: 429 })

  it('shows the translated message when the ZIP download is rate limited', async () => {
    server.use(http.get('*/api/exports/draws/2026', rateLimited))
    render(<ExportButton year={2026} />)
    fireEvent.click(screen.getByRole('button', { name: /Herunterladen|Download/i }))
    expect(await screen.findByText(/Zu viele Versuche/)).toBeInTheDocument()
  })

  it('shows the translated message when a single sheet is rate limited', async () => {
    server.use(http.get('*/api/exports/draws/2026/tuerchen', rateLimited))
    render(<ExportButton year={2026} />)
    fireEvent.click(screen.getByRole('button', { name: /Weitere Exporte/ }))
    fireEvent.click(await screen.findByText('Türchen-Liste'))
    expect(await screen.findByText(/Zu viele Versuche/)).toBeInTheDocument()
  })
})
