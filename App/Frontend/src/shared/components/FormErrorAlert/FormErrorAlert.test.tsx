/**
 * FormErrorAlert Component Tests
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { FormErrorAlert } from './FormErrorAlert'

describe('FormErrorAlert', () => {
  it('renders nothing when no error is provided', () => {
    const { container } = render(<FormErrorAlert />)
    expect(container.querySelector('.ant-alert')).not.toBeInTheDocument()
  })

  it('renders nothing when error is null', () => {
    const { container } = render(<FormErrorAlert error={null} />)
    expect(container.querySelector('.ant-alert')).not.toBeInTheDocument()
  })

  it('renders error message when error is provided', () => {
    const errorMessage = 'Test error message'
    render(<FormErrorAlert error={errorMessage} />)

    expect(screen.getByText(errorMessage)).toBeInTheDocument()
    expect(screen.getByText('Fehler')).toBeInTheDocument()
  })

  it('displays error alert with correct type', () => {
    const { container } = render(<FormErrorAlert error="Test error" />)
    const alert = container.querySelector('.ant-alert-error')
    expect(alert).toBeInTheDocument()
  })

  it('shows close button when onDismiss is provided', () => {
    const handleDismiss = vi.fn()
    render(<FormErrorAlert error="Test error" onDismiss={handleDismiss} />)

    const closeButton = screen.getByRole('button')
    expect(closeButton).toBeInTheDocument()
  })

  it('calls onDismiss when close button is clicked', async () => {
    const handleDismiss = vi.fn()
    const user = userEvent.setup()
    render(<FormErrorAlert error="Test error" onDismiss={handleDismiss} />)

    const closeButton = screen.getByRole('button')
    await user.click(closeButton)

    expect(handleDismiss).toHaveBeenCalledOnce()
  })

  it('does not show close button when onDismiss is not provided', () => {
    const { container } = render(<FormErrorAlert error="Test error" />)
    const closeButton = container.querySelector('.ant-alert-close-icon')
    expect(closeButton).not.toBeInTheDocument()
  })
})
