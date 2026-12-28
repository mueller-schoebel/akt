/**
 * ItemForm.singleBlock.test.tsx
 * Coverage for the "draw all units in one block" switch (AT-210): payload,
 * locked block assignments and the info about removed assignments.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { YearProvider, AuthProvider } from '@shared/context'
import { ItemForm } from './ItemForm'
import type { Item } from '@shared/types/item'

const baseItem: Item = {
  id: 1,
  name: 'Existing Prize',
  quantity: 5,
  donator_id: 1,
  raffle_start_day: 1,
  raffle_end_day: 24,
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

const withAssignments: Item = {
  ...baseItem,
  block_assignments: [
    { id: 1, item_id: 1, block_id: 1, quantity: 2, block_name: 'Block A', created_at: '' },
    { id: 2, item_id: 1, block_id: 1, quantity: 1, block_name: 'Block A', created_at: '' },
  ],
}

const renderForm = (item: Item | undefined, onSuccess = vi.fn()) =>
  render(
    <App>
      <AuthProvider>
        <YearProvider>
          <ItemForm item={item} onSuccess={onSuccess} onCancel={vi.fn()} />
        </YearProvider>
      </AuthProvider>
    </App>
  )

describe('ItemForm single-block switch', () => {
  beforeEach(() => {
    server.use(
      http.get('*/api/donators', () =>
        HttpResponse.json({ donators: [{ id: 1, name: 'Donator A' }], total: 1 })
      ),
      http.get('*/api/blocks', () =>
        HttpResponse.json({ blocks: [{ id: 1, name: 'Block A', start_day: 1, end_day: 24 }] })
      )
    )
  })

  it('shows the switch with its explanation, off by default', async () => {
    renderForm(undefined)
    const toggle = await screen.findByRole('switch', {
      name: 'Alle Einheiten in einem Block verlosen',
    })
    expect(toggle).not.toBeChecked()
    expect(screen.getByText(/gemeinsam an einem Tag/)).toBeInTheDocument()
  })

  it('locks block assignments and sends the flag when switched on (create)', async () => {
    let body: Record<string, unknown> | null = null
    server.use(
      http.post('*/api/items', async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...baseItem, ...body }, { status: 201 })
      })
    )
    const onSuccess = vi.fn()
    renderForm(undefined, onSuccess)

    fireEvent.change(await screen.findByPlaceholderText('z.B. iPhone 15, Gutschein 50€'), {
      target: { value: 'Prize' },
    })
    fireEvent.mouseDown(screen.getAllByRole('combobox')[0])
    fireEvent.click(await screen.findByText('Donator A'))
    fireEvent.change(screen.getAllByRole('spinbutton').slice(-1)[0], { target: { value: '5' } })
    fireEvent.click(screen.getByRole('switch'))

    expect(await screen.findByText(/Block-Zuweisungen sind gesperrt/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Block-Zuordnung hinzufügen/ })).toBeDisabled()

    fireEvent.click(screen.getByRole('button', { name: /Erstellen/ }))
    await waitFor(() => expect(body).not.toBeNull())
    expect(body).toMatchObject({ raffle_as_single_block: true })
    expect(body).not.toHaveProperty('block_assignments')
    await waitFor(() => expect(onSuccess).toHaveBeenCalled())
  })

  it('announces and reports removed assignments when switched on (edit)', async () => {
    let body: Record<string, unknown> | null = null
    server.use(
      http.put('*/api/items/1', async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...baseItem, ...body })
      })
    )
    renderForm(withAssignments)
    await screen.findByDisplayValue('Existing Prize')

    fireEvent.click(screen.getByRole('switch'))
    expect(
      await screen.findByText('2 bestehende Block-Zuweisungen werden beim Speichern entfernt.')
    ).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    await waitFor(() => expect(body).not.toBeNull())
    expect(body).toMatchObject({ raffle_as_single_block: true, block_assignments: [] })
    expect(await screen.findByText('2 Block-Zuweisungen wurden entfernt')).toBeInTheDocument()
  })

  it('pre-fills the switch from the item and keeps assignments locked', async () => {
    renderForm({ ...baseItem, raffle_as_single_block: true })
    await screen.findByDisplayValue('Existing Prize')
    expect(screen.getByRole('switch')).toBeChecked()
    expect(screen.getByRole('button', { name: /Block-Zuordnung hinzufügen/ })).toBeDisabled()
  })
})
