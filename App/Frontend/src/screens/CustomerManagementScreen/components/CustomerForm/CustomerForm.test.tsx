import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { App } from 'antd'
import { analyticsService } from '@shared/services/analytics'
import i18n from '@shared/i18n/i18n'
import CustomerForm from './CustomerForm'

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
  it('explains that notes are part of the personal data export', () => {
    render(
      <App>
        <CustomerForm onSuccess={vi.fn()} onCancel={vi.fn()} />
      </App>
    )
    expect(
      screen.getByRole('button', { description: i18n.t('help.customers.notes', { ns: 'shared' }) })
    ).toBeInTheDocument()
  })
})
