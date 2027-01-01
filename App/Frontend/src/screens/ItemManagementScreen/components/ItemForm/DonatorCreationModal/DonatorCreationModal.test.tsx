/**
 * DonatorCreationModal.test.tsx
 * Tests for DonatorCreationModal component
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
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
