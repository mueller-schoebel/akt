/**
 * ItemForm.blockAssignments.test.tsx
 * Editing block assignments in the prize form (#61): rows without a block,
 * and blocks created from within a row.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { YearProvider, AuthProvider } from '@shared/context'
import { ItemForm } from './ItemForm'
import type { Item } from '@shared/types/item'

const item: Item = {
  id: 1,
  name: 'Existing Prize',
  quantity: 5,
  donator_id: 1,
  raffle_start_day: 3,
  raffle_end_day: 9,
  raffle_as_single_block: false,
  year: 2025,
  unit_price: 10,
  block_assignments: [],
  total_price: 50,
  assigned_quantity: 0,
  available_quantity: 5,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
}

const MISSING_BLOCK = /Bitte in jeder Block-Zuordnung einen Block auswählen/

describe('ItemForm block assignments', () => {
  const onSuccess = vi.fn()
  let itemBody: Record<string, unknown> | null
  let blockBody: Record<string, unknown> | null

  beforeEach(async () => {
    onSuccess.mockClear()
    itemBody = null
    blockBody = null
    server.use(
      http.get('*/api/donators', () =>
        HttpResponse.json({ donators: [{ id: 1, name: 'Donator A' }], total: 1 })
      ),
      http.get('*/api/blocks', () => HttpResponse.json({ blocks: [] })),
      http.post('*/api/blocks', async ({ request }) => {
        blockBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ id: 7, ...blockBody }, { status: 201 })
      }),
      http.put('*/api/items/1', async ({ request }) => {
        itemBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...item, ...itemBody })
      })
    )
    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm item={item} onSuccess={onSuccess} onCancel={vi.fn()} />
          </YearProvider>
        </AuthProvider>
      </App>
    )
    await screen.findByDisplayValue('Existing Prize')
    fireEvent.click(screen.getByRole('button', { name: /Block-Zuordnung hinzufügen/ }))
  })

  const save = () => fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))

  it('refuses to save a row without a block instead of dropping it', async () => {
    save()
    expect(await screen.findByText(MISSING_BLOCK)).toBeInTheDocument()
    expect(itemBody).toBeNull()
    expect(onSuccess).not.toHaveBeenCalled()
  })

  it('ignores an unfinished row once all units are drawn on one day', async () => {
    fireEvent.click(screen.getByRole('switch'))
    save()
    await waitFor(() => expect(onSuccess).toHaveBeenCalled())
    expect(itemBody).toMatchObject({ raffle_as_single_block: true, block_assignments: [] })
  })

  it('offers the raffle period of the prize for a new block and selects it in the row', async () => {
    fireEvent.mouseDown(screen.getAllByRole('combobox').slice(-1)[0])
    fireEvent.click(await screen.findByRole('button', { name: /Neuen Block erstellen/ }))

    const dialog = await screen.findByRole('dialog')
    fireEvent.change(within(dialog).getByLabelText('Block-Name'), { target: { value: 'Neu' } })
    fireEvent.click(within(dialog).getByRole('button', { name: /Erstellen/ }))
    await waitFor(() => expect(blockBody).toEqual({ name: 'Neu', start_day: 3, end_day: 9 }))
    await screen.findByText('Block erfolgreich erstellt')

    save()
    await waitFor(() => expect(itemBody).not.toBeNull())
    expect(itemBody).toHaveProperty('block_assignments', [{ block_id: 7, quantity: 1 }])
  })
})

describe('ItemForm block creation after the draw of the calendar year', () => {
  it('offers no new block and says why', async () => {
    const year = new Date().getUTCFullYear()
    server.use(
      http.get('*/api/donators', () => HttpResponse.json({ donators: [], total: 0 })),
      http.get('*/api/blocks', () => HttpResponse.json({ blocks: [] })),
      http.get('*/api/draws/:year/latest', () =>
        HttpResponse.json({ id: 1, year, draw_at: `${year}-12-01T00:00:00Z` })
      )
    )
    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm item={item} onSuccess={vi.fn()} onCancel={vi.fn()} />
          </YearProvider>
        </AuthProvider>
      </App>
    )
    await screen.findByDisplayValue('Existing Prize')
    fireEvent.click(screen.getByRole('button', { name: /Block-Zuordnung hinzufügen/ }))

    expect(
      await screen.findByText(new RegExp(`Für ${year} wurde bereits eine Ziehung durchgeführt`))
    ).toBeInTheDocument()
    fireEvent.mouseDown(screen.getAllByRole('combobox').slice(-1)[0])
    expect(await screen.findByRole('listbox')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Neuen Block erstellen/ })).not.toBeInTheDocument()
  })
})
