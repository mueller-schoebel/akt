/**
 * The prize dialog asks before it drops input, including input the antd form does not hold.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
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

const DONOR_PLACEHOLDER = 'z.B. Bäckerei Müller'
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

  it('takes back only the question of the donor dialog when its slow save succeeds', async () => {
    const save = { finish: () => {} }
    const saving = new Promise<void>((resolve) => {
      save.finish = resolve
    })
    server.use(
      http.post('*/api/donators', async () => {
        await saving
        return HttpResponse.json({ id: 2, name: 'Neu' }, { status: 201 })
      })
    )
    const onCancel = await renderDialog()
    const keepEditing = () => screen.queryByRole('button', { name: 'Weiter bearbeiten' })
    fireEvent.click(screen.getByRole('button', { name: /Block-Zuordnung hinzufügen/ }))
    fireEvent.mouseDown(document.querySelector('#donator_id')!)
    fireEvent.click(await screen.findByText(/Neuen Spender/))
    const donorName = await screen.findByPlaceholderText(DONOR_PLACEHOLDER)
    fireEvent.change(donorName, { target: { value: 'Neu' } })
    const donorForm = donorName.closest('form')!
    fireEvent.submit(donorForm)
    // Not Escape: in tests antd gives all dialogs one id and would ask the outer one.
    fireEvent.click(within(donorForm).getByRole('button', { name: /Abbrechen/ }))
    await waitFor(() => expect(keepEditing()).toBeInTheDocument())

    save.finish()

    await waitFor(() => expect(keepEditing()).not.toBeInTheDocument())
    expect(onCancel).not.toHaveBeenCalled()
    await waitFor(() =>
      expect(screen.queryByPlaceholderText(DONOR_PLACEHOLDER)).not.toBeInTheDocument()
    )
    // The prize dialog still has its own changes to ask about.
    cancel()
    await waitFor(() => expect(keepEditing()).toBeInTheDocument())
    expect(onCancel).not.toHaveBeenCalled()
  })
})
