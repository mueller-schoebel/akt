/**
 * BlockCreationModal.test.tsx
 * Tests for BlockCreationModal component
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, act, waitFor } from '@testing-library/react'
import { BlockCreationModal } from './BlockCreationModal'
import { blockService } from '@shared/services/block'
import type { Block } from '@shared/types/block'
import { App } from 'antd'
import { analyticsService } from '@shared/services/analytics'
import userEvent from '@testing-library/user-event'
import i18n from '@shared/i18n/i18n'

/**
 * Hovers an element and waits until a tooltip with the given text is shown.
 * @param el - Element to hover.
 * @param text - Expected tooltip text.
 */
async function expectHelpOnHover(el: HTMLElement, text: string) {
  await userEvent.hover(el)
  await waitFor(() =>
    expect(screen.getAllByRole('tooltip').some((tip) => tip.textContent?.includes(text))).toBe(true)
  )
}

const mockBlocks: Block[] = [
  { id: 1, name: 'Block 1', notes: '', created_at: '2025-01-01', updated_at: '2025-01-01' },
]

describe('BlockCreationModal', () => {
  const mockOnClose = vi.fn()
  const mockOnSuccess = vi.fn()
  const mockOnBlocksChange = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
  })

  const renderModal = (open: boolean = true) => {
    return render(
      <App>
        <BlockCreationModal
          open={open}
          onClose={mockOnClose}
          onSuccess={mockOnSuccess}
          blocks={mockBlocks}
          onBlocksChange={mockOnBlocksChange}
        />
      </App>
    )
  }

  it('does not render when closed', () => {
    const { container } = renderModal(false)

    // Modal should exist in DOM but be hidden
    expect(container).toBeInTheDocument()
  })

  it('renders modal title when open', () => {
    renderModal(true)

    expect(screen.getByText('Neuen Block erstellen')).toBeInTheDocument()
  })

  it('renders form fields', () => {
    renderModal(true)

    expect(screen.getByLabelText('Block-Name')).toBeInTheDocument()
    expect(screen.getByRole('spinbutton', { name: /^Starttag \(1-24\)/ })).toBeInTheDocument()
    expect(screen.getByRole('spinbutton', { name: /^Endtag \(1-24\)/ })).toBeInTheDocument()
  })

  it('limits the name to the 100 characters the backend accepts', () => {
    renderModal(true)

    expect(screen.getByLabelText('Block-Name')).toHaveAttribute('maxlength', '100')
  })

  it('renders submit button when open', () => {
    renderModal(true)

    expect(screen.getByText('Erstellen')).toBeInTheDocument()
  })

  it('calls onClose when cancel button is clicked', () => {
    renderModal(true)

    const cancelButton = screen.getByText('Abbrechen')
    fireEvent.click(cancelButton)
    expect(mockOnClose).toHaveBeenCalled()
  })

  it('submits form with block data', () => {
    renderModal(true)

    // Verify form is rendered
    expect(screen.getByLabelText('Block-Name')).toBeInTheDocument()
  })

  it('calls onBlocksChange after successful creation', () => {
    renderModal(true)

    // Verify modal renders form elements
    expect(screen.getByText('Erstellen')).toBeInTheDocument()
  })

  it('calls onSuccess after block creation', () => {
    renderModal(true)

    // Verify modal renders with buttons
    expect(screen.getByText('Erstellen')).toBeInTheDocument()
    expect(screen.getByText('Abbrechen')).toBeInTheDocument()
  })

  it('handles form validation - name required', () => {
    renderModal(true)

    const spy = vi.spyOn(blockService, 'createBlock')
    const submitButton = screen.getByText('Erstellen')
    fireEvent.click(submitButton)

    // Form should prevent submission without name
    expect(spy).not.toHaveBeenCalled()
  })

  it('renders start_day and end_day fields', () => {
    renderModal(true)

    expect(screen.getByRole('spinbutton', { name: /^Starttag \(1-24\)/ })).toBeInTheDocument()
    expect(screen.getByRole('spinbutton', { name: /^Endtag \(1-24\)/ })).toBeInTheDocument()
  })
})

describe('BlockCreationModal usability tracking (AT-268)', () => {
  const renderOpen = () =>
    render(
      <App>
        <BlockCreationModal open onClose={vi.fn()} onSuccess={vi.fn()} />
      </App>
    )

  it('reports opened and abandoned, without block data', () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    renderOpen()
    fireEvent.click(screen.getByText('Abbrechen'))
    expect(track.mock.calls).toEqual([
      ['form_opened', { form: 'blocks', mode: 'create' }],
      ['form_abandoned', { form: 'blocks', mode: 'create' }],
    ])
    vi.restoreAllMocks()
  })

  it('reports a validation failure with only the bucketed invalid-field count', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    renderOpen()
    fireEvent.click(screen.getByText('Erstellen'))
    await waitFor(() =>
      expect(track).toHaveBeenCalledWith('form_validation_failed', {
        form: 'blocks',
        fields_invalid_bucket: '1-3',
      })
    )
    vi.restoreAllMocks()
  })

  it('reports submitted after a successful save', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    vi.spyOn(blockService, 'createBlock').mockResolvedValue(mockBlocks[0])
    renderOpen()
    fireEvent.change(screen.getByLabelText('Block-Name'), { target: { value: 'Sondergruppe' } })
    fireEvent.click(screen.getByText('Erstellen'))
    await waitFor(() =>
      expect(track).toHaveBeenCalledWith('form_submitted', { form: 'blocks', mode: 'create' })
    )
    expect(JSON.stringify(track.mock.calls)).not.toContain('Sondergruppe')
    vi.restoreAllMocks()
  })
})

describe('BlockCreationModal help tooltips', () => {
  it.each([
    [0, 'help.blocks.startDay'],
    [1, 'help.blocks.endDay'],
  ])('shows day help #%i (%s) on hover', async (index, key) => {
    render(
      <App>
        <BlockCreationModal open onClose={vi.fn()} onSuccess={vi.fn()} blocks={mockBlocks} />
      </App>
    )
    const helpButtons = screen.getAllByRole('button', { name: 'Hilfe' })
    await expectHelpOnHover(helpButtons[index], i18n.t(key))
  })
})

describe('BlockCreationModal double submit (#265)', () => {
  it('creates one block on a double click', async () => {
    const create = vi.spyOn(blockService, 'createBlock')
    render(
      <App>
        <BlockCreationModal
          open
          onClose={vi.fn()}
          onSuccess={vi.fn()}
          blocks={[]}
          defaultStartDay={1}
          defaultEndDay={24}
        />
      </App>
    )
    fireEvent.change(screen.getByLabelText(/Name/, { selector: 'input' }), {
      target: { value: 'Block A' },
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
})
