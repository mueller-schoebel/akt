import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { DeliveryMethodSelect } from './DeliveryMethodSelect'

describe('DeliveryMethodSelect', () => {
  it('gives the delivery method select an accessible name (AT-350)', () => {
    render(<DeliveryMethodSelect value={null} options={['Versand']} onSave={vi.fn()} />)

    expect(screen.getByRole('combobox', { name: 'Versandart' })).toBeInTheDocument()
  })
})
