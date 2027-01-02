import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { ImportDonatorsModal } from './ImportDonatorsModal'
import donatorImportService from '@shared/services/donatorImport/donatorImportService'

/**
 * Wraps ImportDonatorsModal with the antd App context it needs for App.useApp() (message API).
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return <App>{children}</App>
}

describe('ImportDonatorsModal', () => {
  const onCancel = vi.fn()
  const onImported = vi.fn()

  beforeEach(() => {
    onCancel.mockClear()
    onImported.mockClear()
  })

  it('explains the expected file format and the target year (AT-298)', async () => {
    render(<ImportDonatorsModal open onCancel={onCancel} onImported={onImported} />, {
      wrapper: TestWrapper,
    })
    const fileHelp = screen.getByRole('button', {
      description: i18n.t('help.donators.importFile', { ns: 'shared' }),
    })
    await userEvent.hover(fileHelp)
    expect(await screen.findByRole('tooltip')).toHaveTextContent(/\.xlsx/)
    expect(
      screen.getByRole('button', {
        description: i18n.t('help.donators.importYear', { ns: 'shared' }),
      })
    ).toBeInTheDocument()
  })

  it('previews a file and shows draft rows with badges', async () => {
    server.use(
      http.post('*/api/donators/import/preview', () =>
        HttpResponse.json({
          donors: [
            {
              name: 'Firma 1',
              email: 'a@b.example.com',
              notes: null,
              items: [
                {
                  name: 'Buch',
                  quantity: 1,
                  unit_price: 0,
                  notes: 'Wert unbekannt',
                  raffle_start_day: 1,
                  raffle_end_day: 24,
                  value_missing: true,
                  quantity_missing: false,
                  merged_row_count: 1,
                },
              ],
            },
          ],
        })
      )
    )

    render(
      <TestWrapper>
        <ImportDonatorsModal open onCancel={onCancel} onImported={onImported} />
      </TestWrapper>
    )

    const file = new File(['dummy'], 'import.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    const input = screen.getByTestId('import-file-input')
    await userEvent.upload(input, file)

    fireEvent.click(screen.getByText('Vorschau anzeigen'))

    await waitFor(() => {
      expect(screen.getByText('Firma 1')).toBeInTheDocument()
      expect(screen.getByText('Buch')).toBeInTheDocument()
      expect(screen.getByText('Wert fehlt')).toBeInTheDocument()
    })
  })

  it('shows the range-invalid and name-too-long badges when the preview flags them', async () => {
    server.use(
      http.post('*/api/donators/import/preview', () =>
        HttpResponse.json({
          donors: [
            {
              name: 'Firma 1',
              email: null,
              notes: 'Spender-Name zu lang (101 Zeichen, max. 100)',
              name_too_long: true,
              items: [
                {
                  name: 'Buch',
                  quantity: 1,
                  unit_price: 5,
                  notes: 'Tagesbereich ungültig',
                  raffle_start_day: 1,
                  raffle_end_day: 24,
                  value_missing: false,
                  quantity_missing: false,
                  merged_row_count: 1,
                  range_invalid: true,
                  name_too_long: false,
                },
              ],
            },
          ],
        })
      )
    )

    render(
      <TestWrapper>
        <ImportDonatorsModal open onCancel={onCancel} onImported={onImported} />
      </TestWrapper>
    )

    const file = new File(['dummy'], 'import.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    await userEvent.upload(screen.getByTestId('import-file-input'), file)
    fireEvent.click(screen.getByText('Vorschau anzeigen'))

    await waitFor(() => {
      expect(screen.getByText('Tagesbereich korrigiert')).toBeInTheDocument()
      expect(screen.getByText('Name zu lang')).toBeInTheDocument()
    })
  })

  it('commits the selected rows and calls onImported', async () => {
    server.use(
      http.post('*/api/donators/import/preview', () =>
        HttpResponse.json({
          donors: [
            {
              name: 'Firma 1',
              email: null,
              notes: null,
              items: [
                {
                  name: 'Buch',
                  quantity: 1,
                  unit_price: 5,
                  notes: '',
                  raffle_start_day: 1,
                  raffle_end_day: 24,
                  value_missing: false,
                  quantity_missing: false,
                  merged_row_count: 1,
                },
              ],
            },
          ],
        })
      ),
      http.post('*/api/donators/import/commit', () =>
        HttpResponse.json({ donators_created: 1, items_created: 1 })
      )
    )

    render(
      <TestWrapper>
        <ImportDonatorsModal open onCancel={onCancel} onImported={onImported} />
      </TestWrapper>
    )

    const file = new File(['dummy'], 'import.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    await userEvent.upload(screen.getByTestId('import-file-input'), file)
    fireEvent.click(screen.getByText('Vorschau anzeigen'))
    await waitFor(() => expect(screen.getByText('Firma 1')).toBeInTheDocument())

    fireEvent.click(screen.getByText('Importieren'))

    await waitFor(() => expect(onImported).toHaveBeenCalled())
  })
})

describe('ImportDonatorsModal discard question', () => {
  it('asks before a loaded preview is dropped', async () => {
    server.use(
      http.post('*/api/donators/import/preview', () => HttpResponse.json({ donors: [] }))
    )
    const onCancel = vi.fn()
    render(<ImportDonatorsModal open onCancel={onCancel} onImported={vi.fn()} />, {
      wrapper: TestWrapper,
    })
    const file = new File(['x'], 'spender.xlsx')
    await userEvent.upload(document.querySelector('input[type="file"]') as HTMLInputElement, file)

    fireEvent.click(screen.getByRole('button', { name: 'Close' }))

    await waitFor(() => expect(screen.getAllByText('Änderungen verwerfen?')).not.toHaveLength(0))
    expect(onCancel).not.toHaveBeenCalled()
  })
})

describe('ImportDonatorsModal double submit (#265)', () => {
  it('imports once on a double click', async () => {
    vi.spyOn(donatorImportService, 'preview').mockResolvedValue([
      { name: 'Firma', items: [{ name: 'Buch', quantity: 1, unit_price: 1 }] },
    ] as never)
    const commit = vi.spyOn(donatorImportService, 'commit')
    render(<ImportDonatorsModal open onCancel={vi.fn()} onImported={vi.fn()} />, {
      wrapper: TestWrapper,
    })
    const input = document.querySelector('input[type="file"]') as HTMLInputElement
    fireEvent.change(input, { target: { files: [new File(['x'], 'import.xlsx')] } })
    fireEvent.click(screen.getByRole('button', { name: /Vorschau/ }))
    const button = await screen.findByRole('button', { name: 'Importieren' })

    commit.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(commit).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(commit).toHaveBeenCalledTimes(1)
  })
})
