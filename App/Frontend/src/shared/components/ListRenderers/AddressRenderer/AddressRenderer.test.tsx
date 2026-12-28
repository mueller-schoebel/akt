/**
 * AddressRenderer Component Tests
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AddressRenderer } from './AddressRenderer'

describe('AddressRenderer', () => {
  it('renders dash when no address information is provided', () => {
    render(<AddressRenderer />)
    expect(screen.getByText('-')).toBeInTheDocument()
  })

  it('displays street when provided', () => {
    const street = 'Musterstraße 123'
    render(<AddressRenderer street={street} />)
    expect(screen.getByText(/Musterstraße 123/)).toBeInTheDocument()
  })

  it('displays postal code and city when provided', () => {
    const postalCode = '12345'
    const city = 'Berlin'
    render(<AddressRenderer postalCode={postalCode} city={city} />)
    expect(screen.getByText(/12345 Berlin/)).toBeInTheDocument()
  })

  it('displays street, postal code and city together', () => {
    const street = 'Musterstraße 123'
    const postalCode = '12345'
    const city = 'Berlin'
    render(<AddressRenderer street={street} postalCode={postalCode} city={city} />)

    expect(screen.getByText(/Musterstraße 123/)).toBeInTheDocument()
    expect(screen.getByText(/12345 Berlin/)).toBeInTheDocument()
  })

  it('displays street with house number', () => {
    const street = 'Musterstraße'
    const houseNumber = '123a'
    render(<AddressRenderer street={street} houseNumber={houseNumber} />)
    expect(screen.getByText(/Musterstraße 123a/)).toBeInTheDocument()
  })

  it('renders dash when all address fields are null', () => {
    render(<AddressRenderer street={null} city={null} postalCode={null} />)
    expect(screen.getByText('-')).toBeInTheDocument()
  })
})
