/**
 * ContactRenderer Component Tests
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ContactRenderer } from './ContactRenderer'

describe('ContactRenderer', () => {
  it('renders dash when no contact information is provided', () => {
    render(<ContactRenderer />)
    expect(screen.getByText('-')).toBeInTheDocument()
  })

  it('displays email when provided', () => {
    const email = 'test@example.com'
    render(<ContactRenderer email={email} />)
    expect(screen.getByText(email)).toBeInTheDocument()
  })

  it('displays phone when provided', () => {
    const phone = '+49 123 456789'
    render(<ContactRenderer phone={phone} />)
    expect(screen.getByText(phone)).toBeInTheDocument()
  })

  it('displays both email and phone when provided', () => {
    const email = 'test@example.com'
    const phone = '+49 123 456789'
    render(<ContactRenderer email={email} phone={phone} />)

    expect(screen.getByText(email)).toBeInTheDocument()
    expect(screen.getByText(phone)).toBeInTheDocument()
  })

  it('displays dash when email and phone are null', () => {
    render(<ContactRenderer email={null} phone={null} />)
    expect(screen.getByText('-')).toBeInTheDocument()
  })

  it('handles empty strings as no contact', () => {
    render(<ContactRenderer email="" phone="" />)
    expect(screen.getByText('-')).toBeInTheDocument()
  })
})
