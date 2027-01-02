/**
 * The prize dialog asks before it drops input, including input the antd form does not hold.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { YearProvider, AuthProvider } from '@shared/context'
import { EntityListFormModal } from '@components/EntityList/EntityListFormModal'
import { ItemForm } from './ItemForm'

const item = {
  id: 1,
  name: 'Existing Prize',
  quantity: 5,
  donator_id: 1,
  raffle_start_day: 1,
  raffle_end_day: 24,
  year: 2025,
  unit_price: 10,
  notes: '',
  block_assignments: [],
}

/**
 * Renders the prize dialog in edit mode and waits for its values.
 * @returns The cancel callback.
 */
async function renderDialog() {
  const onCancel = vi.fn()
  render(
    <App>
      <AuthProvider>
        <YearProvider>
          <EntityListFormModal
            title="Preis bearbeiten"
            open
            onCancel={onCancel}
            width={1000}
            FormComponent={ItemForm}
            formEntityPropName="item"
            editingEntity={item}
            onSuccess={vi.fn()}
          />
        </YearProvider>
      </AuthProvider>
    </App>
  )
  await screen.findByDisplayValue('Existing Prize')
  return onCancel
}

const cancel = () => fireEvent.click(screen.getByRole('button', { name: /Abbrechen/ }))

describe('ItemForm in its dialog', () => {
  beforeEach(() => {
    server.use(
      http.get('*/api/donators', () =>
        HttpResponse.json({ donators: [{ id: 1, name: 'Donator A' }], total: 1 })
      ),
      http.get('*/api/blocks', () => HttpResponse.json({ blocks: [] }))
    )
  })

  it('closes an untouched pre-filled form at once', async () => {
    const onCancel = await renderDialog()

    cancel()

    expect(onCancel).toHaveBeenCalled()
  })

  it('asks when only a block assignment was added', async () => {
    const onCancel = await renderDialog()

    fireEvent.click(screen.getByRole('button', { name: /Block-Zuordnung hinzufügen/ }))
    cancel()

    await waitFor(() => expect(screen.getAllByText('Änderungen verwerfen?')).not.toHaveLength(0))
    expect(onCancel).not.toHaveBeenCalled()
  })
})
