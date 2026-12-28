/**
 * EditableCell.test.tsx
 * Tests for EditableCell component using real integration instead of mocks
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { EditableCell } from './EditableCell'
import type { DrawAssignment } from '@shared/types/draw'
import { App } from 'antd'

describe('EditableCell', () => {
  const mockRecord: DrawAssignment = {
    id: 1,
    item_id: 1,
    item_name: 'Test Item',
    item_value: 50,
    winning_number: 1,
    customer_id: 1,
    customer_name: 'Test Customer',
    customer_address: 'Test Address',
    day: 1,
    status: 'offen',
    delivery_method: 'Persönlich',
    notes: 'Test note',
    pending_change_request: null,
    address_snapshot: null,
  }

  const mockOnUpdate = vi.fn().mockResolvedValue(undefined)

  beforeEach(() => {
    vi.clearAllMocks()
  })

  const renderCell = (
    value: string | null | undefined,
    field: keyof DrawAssignment,
    options?: string[]
  ) => {
    return render(
      <App>
        <EditableCell
          value={value}
          record={mockRecord}
          field={field}
          onUpdate={mockOnUpdate}
          options={options}
        />
      </App>
    )
  }

  it('renders StatusCell for status field', () => {
    renderCell('offen', 'status')
    expect(screen.getByText(/Offen/)).toBeInTheDocument()
  })

  it('renders DeliveryMethodCell for delivery_method field', () => {
    renderCell('Persönlich', 'delivery_method', ['Persönlich', 'Versand'])
    expect(screen.getByText(/Persönlich/)).toBeInTheDocument()
  })

  it('renders NotesCell for notes field', () => {
    renderCell('Test note', 'notes')
    expect(screen.getByText(/Test note/)).toBeInTheDocument()
  })

  it('renders plain text for unknown field', () => {
    renderCell('Some value', 'customer_id')
    expect(screen.getByText(/Some value/)).toBeInTheDocument()
  })

  it('calls onUpdate when status field is edited', async () => {
    renderCell('offen', 'status')

    const combobox = await screen.findByRole('combobox')
    expect(combobox).toBeInTheDocument()

    // Open dropdown
    fireEvent.mouseDown(combobox)

    // Select 'verteilt' option
    const option = await screen.findByText(/Verteilt/)
    fireEvent.click(option)

    await waitFor(() => {
      expect(mockOnUpdate).toHaveBeenCalledWith(mockRecord, 'status', 'verteilt')
    })
  })

  it('calls onUpdate when delivery method field is edited', async () => {
    const { container } = renderCell('Persönlich', 'delivery_method', ['Persönlich', 'Versand'])

    // Wait for combobox to ensure translation is loaded and component fully rendered
    const combobox = await screen.findByRole('combobox')
    expect(combobox).toBeInTheDocument()

    // Get the select wrapper element and trigger mouseDown to open
    const selector = container.querySelector('.ant-select')
    expect(selector).toBeTruthy()
    fireEvent.mouseDown(selector!)

    // Select 'Versand' option using DOM querySelector
    let optionElement: HTMLElement | null = null
    await waitFor(() => {
      optionElement = document.body.querySelector(
        '.ant-select-item-option[title="Versand"]'
      ) as HTMLElement
      expect(optionElement).toBeTruthy()
    })
    fireEvent.click(optionElement!)

    await waitFor(() => {
      expect(mockOnUpdate).toHaveBeenCalledWith(mockRecord, 'delivery_method', 'Versand')
    })
  })

  it('calls onUpdate when notes field is edited', async () => {
    const user = userEvent.setup()
    renderCell('Test note', 'notes')

    // Click to start editing
    const displayElement = screen.getByText(/Test note/)
    await user.click(displayElement)

    // Edit notes
    const textarea = screen.getByRole('textbox')
    await user.clear(textarea)
    await user.type(textarea, 'Changed note')

    // Save using regex to match the button text which includes the checkmark
    const saveButton = screen.getByRole('button', { name: /Speichern/ })
    await user.click(saveButton)

    await waitFor(() => {
      expect(mockOnUpdate).toHaveBeenCalledWith(mockRecord, 'notes', 'Changed note')
    })
  })

  it('skips rendering DeliveryMethodCell if options are missing', () => {
    renderCell('Persönlich', 'delivery_method')

    // Should render plain text instead
    expect(screen.getByText(/Persönlich/)).toBeInTheDocument()
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument()
  })

  it('handles save errors from child components', async () => {
    const failingOnUpdate = vi.fn().mockRejectedValue(new Error('Save failed'))
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

    render(
      <App>
        <EditableCell value="offen" record={mockRecord} field="status" onUpdate={failingOnUpdate} />
      </App>
    )

    const combobox = await screen.findByRole('combobox')
    fireEvent.mouseDown(combobox)

    const option = await screen.findByText(/Verteilt/)
    fireEvent.click(option)

    await waitFor(() => {
      expect(failingOnUpdate).toHaveBeenCalled()
    })

    consoleSpy.mockRestore()
  })

  it('handles null values', () => {
    renderCell(null, 'notes')
    expect(screen.getByText(/Klicken zum Bearbeiten/)).toBeInTheDocument()
  })

  it('handles undefined values', () => {
    const { container } = renderCell(undefined, 'customer_id')

    const span = container.querySelector('span')
    expect(span).toBeInTheDocument()
  })
})
