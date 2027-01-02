/**
 * DonatorCreationModal.test.tsx
 * Tests for DonatorCreationModal component
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react'
import { App } from 'antd'
import { DonatorCreationModal } from './DonatorCreationModal'
import { donatorService } from '@shared/services/donator'
import type { Donator } from '@shared/types/donator'

const mockDonators: Donator[] = [
  {
    id: 1,
    name: 'Bestehender Spender',
    street: '',
    house_number: '',
    city: '',
    postal_code: '',
    phone: '',
    email: '',
    has_logo: false,
    raffle_items_on_single_day: false,
    created_at: '2025-01-01',
    updated_at: '2025-01-01',
  },
]

describe('DonatorCreationModal', () => {
  const mockOnClose = vi.fn()
  const mockOnSuccess = vi.fn()
  const mockOnDonatorsChange = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
  })

  const renderModal = (open: boolean = true) => {
    return render(
      <App>
        <DonatorCreationModal
          open={open}
          onClose={mockOnClose}
          onSuccess={mockOnSuccess}
          donators={mockDonators}
          onDonatorsChange={mockOnDonatorsChange}
        />
      </App>
    )
  }

  it('renders modal title when open', () => {
    renderModal(true)

    expect(screen.getByText('Neuen Spender erstellen')).toBeInTheDocument()
  })

  it('renders the name field', () => {
    renderModal(true)

    expect(screen.getByLabelText('Spender-Name')).toBeInTheDocument()
  })

  it('calls onClose when cancel button is clicked', () => {
    renderModal(true)

    fireEvent.click(screen.getByText('Abbrechen'))
    expect(mockOnClose).toHaveBeenCalled()
  })

  it('does not submit without a name', () => {
    renderModal(true)

    const spy = vi.spyOn(donatorService, 'createDonator')
    fireEvent.click(screen.getByText('Erstellen'))

    expect(spy).not.toHaveBeenCalled()
  })

  it('creates the donator, updates the list, and calls onSuccess with the new donator', async () => {
    const newDonator: Donator = {
      id: 2,
      name: 'Neuer Spender',
      street: '',
      house_number: '',
      city: '',
      postal_code: '',
      phone: '',
      email: '',
      has_logo: false,
      raffle_items_on_single_day: false,
      created_at: '2026-01-01',
      updated_at: '2026-01-01',
    }
    vi.spyOn(donatorService, 'createDonator').mockResolvedValue(newDonator)

    renderModal(true)

    fireEvent.change(screen.getByLabelText('Spender-Name'), {
      target: { value: 'Neuer Spender' },
    })
    fireEvent.click(screen.getByText('Erstellen'))

    await waitFor(() => {
      expect(donatorService.createDonator).toHaveBeenCalledWith({ name: 'Neuer Spender' })
    })
    await waitFor(() => {
      expect(mockOnDonatorsChange).toHaveBeenCalledWith([...mockDonators, newDonator])
      expect(mockOnSuccess).toHaveBeenCalledWith(newDonator)
      expect(mockOnClose).toHaveBeenCalled()
    })
  })

  it('shows a translated error message when creation fails', async () => {
    vi.spyOn(donatorService, 'createDonator').mockRejectedValue(new Error('boom'))

    renderModal(true)

    fireEvent.change(screen.getByLabelText('Spender-Name'), {
      target: { value: 'Fehlerhafter Spender' },
    })
    fireEvent.click(screen.getByText('Erstellen'))

    await waitFor(() => {
      expect(screen.getByText('Fehler beim Erstellen des Spenders')).toBeInTheDocument()
    })
    expect(mockOnSuccess).not.toHaveBeenCalled()
  })
})

describe('DonatorCreationModal double submit (#265)', () => {
  it('creates one donator on a double click', async () => {
    const create = vi.spyOn(donatorService, 'createDonator')
    render(
      <App>
        <DonatorCreationModal
          open
          onClose={vi.fn()}
          onSuccess={vi.fn()}
          donators={[]}
          onDonatorsChange={vi.fn()}
        />
      </App>
    )
    fireEvent.change(screen.getByLabelText(/Name/, { selector: 'input' }), {
      target: { value: 'Firma' },
    })
    const button = screen.getByRole('button', { name: /Erstellen/ })

    create.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(create).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(create).toHaveBeenCalledTimes(1)
  })

  it('gives its fields ids of their own, so they cannot clash with the prize form', () => {
    render(
      <App>
        <DonatorCreationModal
          open
          onClose={vi.fn()}
          onSuccess={vi.fn()}
          donators={[]}
          onDonatorsChange={vi.fn()}
        />
      </App>
    )
    expect(screen.getByLabelText(/Name/, { selector: 'input' }).id).toBe('donator_quick_name')
  })
})
