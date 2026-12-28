import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ThemeProvider } from './ThemeContext'
import { useThemeMode } from './useThemeMode'
import { THEME_STORAGE_KEY } from './themeMode'

type Listener = (e: { matches: boolean }) => void

/**
 * Installs a controllable `matchMedia`.
 * @param initialDark - Initial OS dark preference.
 * @returns A function that flips the OS preference and notifies listeners.
 */
function mockMatchMedia(initialDark: boolean) {
  const listeners = new Set<Listener>()
  let dark = initialDark
  window.matchMedia = vi.fn().mockImplementation(() => ({
    get matches() {
      return dark
    },
    addEventListener: (_: string, l: Listener) => listeners.add(l),
    removeEventListener: (_: string, l: Listener) => listeners.delete(l),
  })) as unknown as typeof window.matchMedia
  return (next: boolean) => {
    dark = next
    listeners.forEach((l) => l({ matches: next }))
  }
}

function Probe() {
  const { mode, resolved, setMode } = useThemeMode()
  return (
    <>
      <span data-testid="state">{`${mode}/${resolved}`}</span>
      <button onClick={() => setMode('dark')}>dark</button>
      <button onClick={() => setMode('system')}>system</button>
    </>
  )
}

const renderProbe = () =>
  render(
    <ThemeProvider>
      <Probe />
    </ThemeProvider>
  )

const original = window.matchMedia

beforeEach(() => window.localStorage.clear())
afterEach(() => {
  window.matchMedia = original
  document.documentElement.removeAttribute('data-theme')
})

describe('ThemeProvider (AT-292)', () => {
  it('falls back to prefers-color-scheme when nothing is stored', () => {
    mockMatchMedia(true)
    renderProbe()
    expect(screen.getByTestId('state')).toHaveTextContent('system/dark')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })

  it('uses the stored choice over the OS preference', () => {
    mockMatchMedia(true)
    window.localStorage.setItem(THEME_STORAGE_KEY, 'light')
    renderProbe()
    expect(screen.getByTestId('state')).toHaveTextContent('light/light')
    expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  })

  it('persists a new choice and applies it', async () => {
    mockMatchMedia(false)
    renderProbe()
    await userEvent.click(screen.getByRole('button', { name: 'dark' }))
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })

  it('reacts to an OS change while on system, but not on an explicit mode', async () => {
    const setOs = mockMatchMedia(false)
    renderProbe()
    act(() => setOs(true))
    expect(screen.getByTestId('state')).toHaveTextContent('system/dark')
    await userEvent.click(screen.getByRole('button', { name: 'dark' }))
    act(() => setOs(false))
    expect(screen.getByTestId('state')).toHaveTextContent('dark/dark')
  })

  it('still works when localStorage throws', async () => {
    mockMatchMedia(false)
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    renderProbe()
    expect(screen.getByTestId('state')).toHaveTextContent('system/light')
    await userEvent.click(screen.getByRole('button', { name: 'dark' }))
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
    vi.restoreAllMocks()
  })

  it('syncs a change made in another tab', () => {
    mockMatchMedia(false)
    renderProbe()
    act(() => {
      window.dispatchEvent(
        new StorageEvent('storage', { key: THEME_STORAGE_KEY, newValue: 'dark' })
      )
    })
    expect(screen.getByTestId('state')).toHaveTextContent('dark/dark')
  })

  it('forces the light theme while printing and restores dark afterwards (AT-293)', () => {
    mockMatchMedia(false)
    window.localStorage.setItem(THEME_STORAGE_KEY, 'dark')
    renderProbe()
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
    act(() => {
      window.dispatchEvent(new Event('beforeprint'))
    })
    expect(document.documentElement).toHaveAttribute('data-theme', 'light')
    expect(screen.getByTestId('state')).toHaveTextContent('dark/light')
    act(() => {
      window.dispatchEvent(new Event('afterprint'))
    })
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })

  it('useThemeMode throws outside a provider', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => render(<Probe />)).toThrow(/ThemeProvider/)
    spy.mockRestore()
  })
})
