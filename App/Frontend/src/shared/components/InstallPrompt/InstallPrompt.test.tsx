import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from 'antd'
import type { InstallPromptResult } from '@shared/hooks/useInstallPrompt'
import { InstallPrompt } from './InstallPrompt'

const mockHook = vi.hoisted(() => vi.fn())
vi.mock('@shared/hooks/useInstallPrompt', () => ({ useInstallPrompt: mockHook }))

const promptInstall = vi.fn()
const setHook = (status: InstallPromptResult['status']) =>
  mockHook.mockReturnValue({ status, promptInstall })

const renderIt = () =>
  render(
    <App>
      <InstallPrompt />
    </App>
  )

beforeEach(() => {
  promptInstall.mockReset().mockResolvedValue('accepted')
})

describe('InstallPrompt', () => {
  it.each(['unavailable', 'installed'] as const)('renders nothing while %s', (status) => {
    setHook(status)
    const { container } = renderIt()
    expect(container.querySelector('button')).toBeNull()
  })

  it('shows an install button that opens the native prompt when available', () => {
    setHook('available')
    renderIt()
    fireEvent.click(screen.getByRole('button', { name: 'App installieren' }))
    expect(promptInstall).toHaveBeenCalledOnce()
  })

  it('does not open any dialog after the user dismissed the native prompt', async () => {
    setHook('available')
    promptInstall.mockResolvedValue('dismissed')
    renderIt()
    fireEvent.click(screen.getByRole('button', { name: 'App installieren' }))
    expect(promptInstall).toHaveBeenCalledOnce()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('opens the manual "Zum Home-Bildschirm" hint on iOS and can close it', async () => {
    setHook('ios')
    renderIt()
    fireEvent.click(screen.getByRole('button', { name: 'App installieren' }))
    expect(await screen.findByRole('dialog')).toBeInTheDocument()
    expect(screen.getByText(/Zum Home-Bildschirm/)).toBeInTheDocument()
    expect(promptInstall).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Verstanden' }))
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })
})
