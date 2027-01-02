/**
 * ItemForm.donatorSingleDay.test.tsx
 * The donor switch "all prizes on one day" (#47) takes precedence over the
 * prize's own switch and locks the block assignments in the prize form.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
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
  raffle_start_day: 1,
  raffle_end_day: 24,
  raffle_as_single_block: false,
  year: 2025,
  unit_price: 10,
  block_assignments: [
    { id: 1, item_id: 1, block_id: 1, quantity: 2, block_name: 'Block A', created_at: '' },
  ],
  total_price: 50,
  assigned_quantity: 2,
  available_quantity: 3,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
}

const renderForm = (value: Item) =>
  render(
    <App>
      <AuthProvider>
        <YearProvider>
          <ItemForm item={value} onSuccess={vi.fn()} onCancel={vi.fn()} />
        </YearProvider>
      </AuthProvider>
    </App>
  )

const MANAGED = /Über den Spender geregelt/
const addButton = () => screen.getByRole('button', { name: /Block-Zuordnung hinzufügen/ })

describe('ItemForm with a single-day donor', () => {
  let body: Record<string, unknown> | null

  beforeEach(() => {
    body = null
    server.use(
      http.get('*/api/donators', () =>
        HttpResponse.json({
          donators: [
            { id: 1, name: 'Free Donor', raffle_items_on_single_day: false },
            { id: 2, name: 'One-Day Donor', raffle_items_on_single_day: true },
          ],
          total: 2,
        })
      ),
      http.get('*/api/blocks', () =>
        HttpResponse.json({ blocks: [{ id: 1, name: 'Block A', start_day: 1, end_day: 24 }] })
      ),
      http.put('*/api/items/1', async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...item, ...body })
      })
    )
  })

  it('locks switch and block table, and keeps the own switch value on save', async () => {
    renderForm({ ...item, donator_id: 2, raffle_as_single_block: true, block_assignments: [] })
    expect(await screen.findByText(MANAGED)).toBeInTheDocument()
    expect(screen.getByRole('switch')).toBeDisabled()
    expect(addButton()).toBeDisabled()

    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    await waitFor(() => expect(body).not.toBeNull())
    expect(body).toMatchObject({ raffle_as_single_block: true, block_assignments: [] })
  })

  it('announces and removes the assignments when the prize moves to such a donor', async () => {
    renderForm(item)
    await screen.findByText('Free Donor')
    expect(screen.queryByText(MANAGED)).not.toBeInTheDocument()
    expect(addButton()).toBeEnabled()

    fireEvent.mouseDown(screen.getAllByRole('combobox')[0])
    fireEvent.click(await screen.findByText('One-Day Donor'))
    expect(await screen.findByText(MANAGED)).toBeInTheDocument()
    expect(
      screen.getByText('1 bestehende Block-Zuordnungen werden beim Speichern entfernt.')
    ).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    await waitFor(() => expect(body).not.toBeNull())
    expect(body).toMatchObject({
      donator_id: 2,
      raffle_as_single_block: false,
      block_assignments: [],
    })
    expect(await screen.findByText('1 Block-Zuordnungen wurden entfernt')).toBeInTheDocument()
  })
})
