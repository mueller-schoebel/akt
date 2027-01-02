import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, act } from '@testing-library/react'
import { App } from 'antd'
import { analyticsService } from '@shared/services/analytics'
import CustomerForm from './CustomerForm'
import { customerService } from '@shared/services/customer'

afterEach(() => vi.restoreAllMocks())

describe('CustomerForm usability tracking (AT-268)', () => {
  it('reports a validation failure with form name and bucketed count only', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    const onSuccess = vi.fn()
    render(
      <App>
        <CustomerForm onSuccess={onSuccess} onCancel={vi.fn()} />
      </App>
    )

    fireEvent.click(screen.getByRole('button', { name: /Erstellen/ }))

    await waitFor(() =>
      expect(track).toHaveBeenCalledWith('form_validation_failed', {
        form: 'customers',
        fields_invalid_bucket: '1-3',
      })
    )
    expect(onSuccess).not.toHaveBeenCalled()
  })
})

describe('CustomerForm help (AT-298)', () => {
  it('explains that notes are not part of the personal data export', () => {
    render(
      <App>
        <CustomerForm onSuccess={vi.fn()} onCancel={vi.fn()} />
      </App>
    )
    expect(
      screen.getByRole('button', {
        description: /Datenauskunft des Kunden enthält diese Notizen nicht/,
      })
    ).toHaveAccessibleDescription(/keine Angaben über andere Personen/)
  })
})

describe('CustomerForm double submit (#265)', () => {
  it('creates one customer on a double click and can be retried after a failure', async () => {
    const create = vi.spyOn(customerService, 'createCustomer')
    render(
      <App>
        <CustomerForm onSuccess={vi.fn()} onCancel={vi.fn()} />
      </App>
    )
    fireEvent.change(screen.getByLabelText(/Vorname/), { target: { value: 'Ada' } })
    fireEvent.change(screen.getByLabelText(/Nachname/), { target: { value: 'Lovelace' } })
    const button = screen.getByRole('button', { name: /Erstellen/ })

    let fail = () => {}
    create.mockImplementation(() => new Promise((_, reject) => (fail = () => reject(new Error()))))
    fireEvent.click(button)
    await waitFor(() => expect(create).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(create).toHaveBeenCalledTimes(1)
    await act(async () => fail())

    fireEvent.click(button)
    await waitFor(() => expect(create).toHaveBeenCalledTimes(2))
  })
})
