/**
 * DeliveryMethodCell.test.tsx
 * Tests for DeliveryMethodCell component using real integration instead of mocks
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { DeliveryMethodCell } from './DeliveryMethodCell'
import { App } from 'antd'

describe('DeliveryMethodCell', () => {
  const defaultOptions = ['Persönlich', 'Versand', 'Abholung']

  it('renders delivery method select', () => {
    const mockSave = vi.fn()
    render(
      <App>
        <DeliveryMethodCell
          value="Persönlich"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={false}
        />
      </App>
    )

    expect(screen.getByText('Persönlich')).toBeInTheDocument()
  })

  it('displays all delivery method options', async () => {
    const mockSave = vi.fn()
    const { container } = render(
      <App>
        <DeliveryMethodCell
          value="Persönlich"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={false}
        />
      </App>
    )

    expect(screen.getByText('Persönlich')).toBeInTheDocument()

    // Open dropdown
    const select = container.querySelector('.ant-select')
    expect(select).toBeTruthy()
    fireEvent.mouseDown(select!)

    // Verify all options are visible in the dropdown via attributes
    await waitFor(() => {
      expect(document.body.querySelector('.ant-select-item-option[title="Versand"]')).toBeTruthy()
      expect(document.body.querySelector('.ant-select-item-option[title="Abholung"]')).toBeTruthy()
    })
  })

  it('calls onSave when delivery method changes', async () => {
    const mockSave = vi.fn().mockResolvedValue(undefined)
    const { container } = render(
      <App>
        <DeliveryMethodCell
          value="Persönlich"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={false}
        />
      </App>
    )

    // Open dropdown
    const select = container.querySelector('.ant-select')
    expect(select).toBeTruthy()
    fireEvent.mouseDown(select!)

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
      expect(mockSave).toHaveBeenCalledWith('Versand')
    })
  })

  it('disables select when loading', () => {
    const mockSave = vi.fn()
    render(
      <App>
        <DeliveryMethodCell
          value="Persönlich"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={true}
        />
      </App>
    )

    const combobox = screen.getByRole('combobox')
    expect(combobox).toBeDisabled()
  })

  it('handles null value', () => {
    const mockSave = vi.fn()
    render(
      <App>
        <DeliveryMethodCell
          value={null}
          options={defaultOptions}
          onSave={mockSave}
          isLoading={false}
        />
      </App>
    )

    expect(screen.getByText('Versandart wählen oder eingeben...')).toBeInTheDocument()
  })

  it('updates value when prop changes', async () => {
    const mockSave = vi.fn()
    const { rerender } = render(
      <App>
        <DeliveryMethodCell
          value="Persönlich"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={false}
        />
      </App>
    )

    expect(screen.getByText('Persönlich')).toBeInTheDocument()

    rerender(
      <App>
        <DeliveryMethodCell
          value="Versand"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={false}
        />
      </App>
    )

    expect(screen.getByText('Versand')).toBeInTheDocument()
  })

  it('handles empty options array', () => {
    const mockSave = vi.fn()
    render(
      <App>
        <DeliveryMethodCell value="Persönlich" options={[]} onSave={mockSave} isLoading={false} />
      </App>
    )

    expect(screen.getByText('Persönlich')).toBeInTheDocument()
  })

  it('passes disabled state correctly to select', () => {
    const mockSave = vi.fn()
    const { rerender } = render(
      <App>
        <DeliveryMethodCell
          value="Persönlich"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={false}
        />
      </App>
    )

    expect(screen.getByRole('combobox')).not.toBeDisabled()

    rerender(
      <App>
        <DeliveryMethodCell
          value="Persönlich"
          options={defaultOptions}
          onSave={mockSave}
          isLoading={true}
        />
      </App>
    )

    expect(screen.getByRole('combobox')).toBeDisabled()
  })
})
