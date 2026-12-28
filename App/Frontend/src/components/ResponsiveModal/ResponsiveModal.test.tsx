import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import type { ReactElement } from 'react'
import userEvent from '@testing-library/user-event'
import { ResponsiveModal } from './ResponsiveModal'
import { useIsMobile } from '@shared/hooks'

vi.mock('@shared/hooks', () => ({ useIsMobile: vi.fn() }))

const mockUseIsMobile = vi.mocked(useIsMobile)

describe('ResponsiveModal', () => {
  it('renders as a centered Modal on desktop', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    render(
      <ResponsiveModal title="Test Title" open onCancel={vi.fn()}>
        <div>modal content</div>
      </ResponsiveModal>
    )
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(screen.getByText('Test Title')).toBeInTheDocument()
    expect(screen.getByText('modal content')).toBeInTheDocument()
    // Desktop path has no back-arrow header — that's mobile-only chrome.
    expect(screen.queryByLabelText(/back|zurück/i)).not.toBeInTheDocument()
  })

  it('renders as a full-screen drawer with a back arrow on mobile', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    render(
      <ResponsiveModal title="Test Title" open onCancel={vi.fn()}>
        <div>modal content</div>
      </ResponsiveModal>
    )
    expect(screen.getByText('Test Title')).toBeInTheDocument()
    expect(screen.getByText('modal content')).toBeInTheDocument()
    expect(screen.getByLabelText(/back|zurück/i)).toBeInTheDocument()
  })

  it('calls onCancel when the mobile back arrow is clicked', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    const onCancel = vi.fn()
    render(
      <ResponsiveModal title="Test Title" open onCancel={onCancel}>
        <div>modal content</div>
      </ResponsiveModal>
    )
    await userEvent.click(screen.getByLabelText(/back|zurück/i))
    expect(onCancel).toHaveBeenCalledTimes(1)
  })

  it('renders footer content on mobile when provided', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    render(
      <ResponsiveModal title="Test Title" open onCancel={vi.fn()} footer={<button>Save</button>}>
        <div>modal content</div>
      </ResponsiveModal>
    )
    expect(screen.getByRole('button', { name: 'Save' })).toBeInTheDocument()
  })

  it('does not render when closed', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    render(
      <ResponsiveModal title="Test Title" open={false} onCancel={vi.fn()}>
        <div>modal content</div>
      </ResponsiveModal>
    )
    expect(screen.queryByText('modal content')).not.toBeInTheDocument()
  })

  it('keeps typed form input when the viewport switches between desktop and mobile', async () => {
    const modal = (): ReactElement => (
      <ResponsiveModal title="Test Title" open onCancel={vi.fn()}>
        <input aria-label="name" />
      </ResponsiveModal>
    )
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    const { rerender } = render(modal())
    await userEvent.type(screen.getByLabelText('name'), 'Hallo')

    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    rerender(modal())

    expect(screen.getByLabelText('name')).toHaveValue('Hallo')
    expect(screen.getByLabelText(/back|zurück/i)).toBeInTheDocument()
  })
})
