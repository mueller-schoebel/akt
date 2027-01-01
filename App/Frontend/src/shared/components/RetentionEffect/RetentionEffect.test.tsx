import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { RetentionEffect } from './RetentionEffect'

describe('RetentionEffect', () => {
  it('names every shortened period, also one that was unlimited before', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <RetentionEffect
          preview={{
            shortened: true,
            periods: [
              { group: 'customers', old_months: 36, new_months: 24 },
              { group: 'donors', old_months: 0, new_months: 72 },
            ],
            affected_customers: 5,
            affected_donors: 1,
            additional_customers: 3,
            additional_donors: 1,
            spared_customers_open_prize: 0,
          }}
        >
          5 fällig
        </RetentionEffect>
      </I18nextProvider>
    )

    expect(screen.getByText('Kunden: 36 → 24 Monate')).toBeInTheDocument()
    expect(screen.getByText('Spender: unbegrenzt → 72 Monate')).toBeInTheDocument()
    expect(screen.getByText('5 fällig')).toBeInTheDocument()
    expect(screen.getByText(/3 Kunden und 1 Spender/)).toBeInTheDocument()
  })
})
