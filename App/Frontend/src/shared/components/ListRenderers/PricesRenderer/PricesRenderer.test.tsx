/**
 * PricesRenderer Component Tests
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { PricesRenderer } from './PricesRenderer'

describe('PricesRenderer', () => {
  it('renders dash when no prices are provided', () => {
    render(<PricesRenderer currency="EUR" />)
    expect(screen.getByText('-')).toBeInTheDocument()
  })

  it('formats unit price correctly', () => {
    render(<PricesRenderer unitPrice={19.99} currency="EUR" />)
    expect(screen.getByText(/19,99 €/)).toBeInTheDocument()
  })

  it('displays both unit price and total price', () => {
    render(<PricesRenderer unitPrice={19.99} totalPrice={99.95} currency="EUR" />)

    expect(screen.getByText(/19,99 €/)).toBeInTheDocument()
    expect(screen.getByText(/99,95 € \(ges\.\)/)).toBeInTheDocument()
  })

  it('handles zero prices', () => {
    render(<PricesRenderer unitPrice={0} currency="EUR" />)
    expect(screen.getByText(/0,00 €/)).toBeInTheDocument()
  })

  it('handles large prices', () => {
    render(<PricesRenderer unitPrice={9999.99} currency="EUR" />)
    // German locale uses . as thousands separator, so 9999.99 becomes "9.999,99"
    expect(screen.getByText(/9\.999,99/)).toBeInTheDocument()
  })

  it('renders dash when prices are undefined', () => {
    render(<PricesRenderer unitPrice={undefined} totalPrice={undefined} currency="EUR" />)
    expect(screen.getByText('-')).toBeInTheDocument()
  })

  it('formats using the currency-customary convention, not the UI language', () => {
    render(<PricesRenderer unitPrice={10} currency="USD" />)
    expect(screen.getByText('$10.00')).toBeInTheDocument()
  })
})
