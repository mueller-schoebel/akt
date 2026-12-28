/**
 * FormActionButtons Component Tests
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { FormActionButtons } from './FormActionButtons'

describe('FormActionButtons', () => {
  it('renders submit and cancel buttons', () => {
    const handleCancel = vi.fn()
    render(<FormActionButtons onCancel={handleCancel} />)

    expect(screen.getByRole('button', { name: /erstellen/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /abbrechen/i })).toBeInTheDocument()
  })

  it('shows update label when isEditing is true', () => {
    const handleCancel = vi.fn()
    render(<FormActionButtons onCancel={handleCancel} isEditing={true} />)

    expect(screen.getByRole('button', { name: /aktualisieren/i })).toBeInTheDocument()
  })

  it('calls onCancel when cancel button is clicked', async () => {
    const handleCancel = vi.fn()
    const user = userEvent.setup()
    render(<FormActionButtons onCancel={handleCancel} />)

    await user.click(screen.getByRole('button', { name: /abbrechen/i }))

    expect(handleCancel).toHaveBeenCalledOnce()
  })

  it('shows loading state on submit button', () => {
    const handleCancel = vi.fn()
    render(<FormActionButtons onCancel={handleCancel} isLoading={true} />)

    const submitButton = screen.getByRole('button', { name: /erstellen/i })
    // In Ant Design, loading state is represented by the ant-btn-loading class
    expect(submitButton).toHaveClass('ant-btn-loading')
  })

  it('renders custom labels', () => {
    const handleCancel = vi.fn()
    render(
      <FormActionButtons
        onCancel={handleCancel}
        createLabel="Hinzufügen"
        updateLabel="Speichern"
        cancelLabel="Zurück"
      />
    )

    expect(screen.getByRole('button', { name: /hinzufügen/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /zurück/i })).toBeInTheDocument()
  })

  it('renders icons when showIcon is true', () => {
    const handleCancel = vi.fn()
    const { container } = render(<FormActionButtons onCancel={handleCancel} showIcon={true} />)

    const icons = container.querySelectorAll('.anticon')
    expect(icons.length).toBeGreaterThan(0)
  })

  it('does not render icons when showIcon is false', () => {
    const handleCancel = vi.fn()
    const { container } = render(<FormActionButtons onCancel={handleCancel} showIcon={false} />)

    const icons = container.querySelectorAll('.anticon')
    // Should only have spinner icon if loading, but not SaveOutlined/CloseOutlined
    expect(icons.length).toBe(0)
  })
})
