import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ThemeProvider } from '@shared/context/ThemeContext'
import { AppHeader } from './AppHeader'

const mockHook = vi.hoisted(() => vi.fn())
vi.mock('@shared/hooks/useInstallPrompt', () => ({ useInstallPrompt: mockHook }))

describe('AppHeader', () => {
  beforeEach(() => {
    mockHook.mockReturnValue({ status: 'unavailable', promptInstall: vi.fn() })
  })

  it('shows the install button only when the app can be installed', () => {
    const { rerender } = render(
      <ThemeProvider>
        <AppHeader isMobile={false}>
          <span>controls</span>
        </AppHeader>
      </ThemeProvider>
    )
    expect(screen.queryByRole('button', { name: 'App installieren' })).not.toBeInTheDocument()
    mockHook.mockReturnValue({ status: 'available', promptInstall: vi.fn() })
    rerender(
      <ThemeProvider>
        <AppHeader isMobile={false}>
          <span>controls</span>
        </AppHeader>
      </ThemeProvider>
    )
    expect(screen.getByRole('button', { name: 'App installieren' })).toBeInTheDocument()
  })

  it('renders the shared brand and the caller-supplied controls', () => {
    render(
      <ThemeProvider>
        <AppHeader isMobile={false}>
          <button type="button">controls</button>
        </AppHeader>
      </ThemeProvider>
    )
    expect(screen.getAllByRole('img')[0]).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'controls' })).toBeInTheDocument()
  })

  it('renders the same brand block on mobile', () => {
    render(
      <ThemeProvider>
        <AppHeader isMobile>
          <span>controls</span>
        </AppHeader>
      </ThemeProvider>
    )
    expect(screen.getAllByRole('img')[0]).toBeInTheDocument()
  })

  it.each([false, true])('shows the theme toggle (isMobile=%s)', (isMobile) => {
    render(
      <ThemeProvider>
        <AppHeader isMobile={isMobile}>
          <span>controls</span>
        </AppHeader>
      </ThemeProvider>
    )
    expect(screen.getByRole('button', { name: 'Farbschema' })).toBeInTheDocument()
  })
})
