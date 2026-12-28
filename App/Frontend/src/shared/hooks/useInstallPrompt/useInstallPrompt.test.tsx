import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useInstallPrompt } from './useInstallPrompt'

const IOS_SAFARI =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1'
const IOS_CHROME =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/124.0 Mobile/15E148 Safari/604.1'
const ANDROID_CHROME =
  'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36'

const setUa = (ua: string, standalone?: boolean) => {
  vi.spyOn(window.navigator, 'userAgent', 'get').mockReturnValue(ua)
  Object.defineProperty(window.navigator, 'standalone', { value: standalone, configurable: true })
}
const stubDisplayMode = (standalone: boolean) => {
  window.matchMedia = vi.fn().mockImplementation((q: string) => ({
    matches: standalone && q === '(display-mode: standalone)',
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  })) as unknown as typeof window.matchMedia
}

/**
 * A minimal BeforeInstallPromptEvent.
 * @param outcome - What the user's choice resolves to.
 * @returns A cancelable event with `prompt` and `userChoice`.
 */
const makeEvent = (outcome: 'accepted' | 'dismissed' = 'accepted') => {
  const event = new Event('beforeinstallprompt', { cancelable: true }) as Event & {
    prompt: ReturnType<typeof vi.fn>
    userChoice: Promise<{ outcome: string; platform: string }>
  }
  event.prompt = vi.fn().mockResolvedValue(undefined)
  event.userChoice = Promise.resolve({ outcome, platform: 'web' })
  return event
}

afterEach(() => {
  vi.restoreAllMocks()
  Object.defineProperty(window.navigator, 'standalone', { value: undefined, configurable: true })
})

describe('useInstallPrompt', () => {
  it('starts unavailable on a browser that never fires beforeinstallprompt', () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    expect(result.current.status).toBe('unavailable')
  })

  it('captures beforeinstallprompt, suppresses the mini-infobar and becomes available', () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    const event = makeEvent()
    act(() => {
      window.dispatchEvent(event)
    })
    expect(event.defaultPrevented).toBe(true)
    expect(result.current.status).toBe('available')
  })

  it('calls prompt() and reports the accepted outcome', async () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    const event = makeEvent('accepted')
    act(() => {
      window.dispatchEvent(event)
    })
    let outcome: string | undefined
    await act(async () => {
      outcome = await result.current.promptInstall()
    })
    expect(event.prompt).toHaveBeenCalledOnce()
    expect(outcome).toBe('accepted')
  })

  it('drops the consumed event after the user dismissed the dialog', async () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    act(() => {
      window.dispatchEvent(makeEvent('dismissed'))
    })
    let outcome: string | undefined
    await act(async () => {
      outcome = await result.current.promptInstall()
    })
    expect(outcome).toBe('dismissed')
    expect(result.current.status).toBe('unavailable')
  })

  it('returns unavailable from promptInstall when no event was captured', async () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    let outcome: string | undefined
    await act(async () => {
      outcome = await result.current.promptInstall()
    })
    expect(outcome).toBe('unavailable')
  })

  it('switches to installed on the appinstalled event', () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    act(() => {
      window.dispatchEvent(makeEvent())
    })
    act(() => {
      window.dispatchEvent(new Event('appinstalled'))
    })
    expect(result.current.status).toBe('installed')
  })

  it('is installed when running in display-mode standalone', () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(true)
    const { result } = renderHook(() => useInstallPrompt())
    expect(result.current.status).toBe('installed')
  })

  it('offers the manual hint on iOS Safari', () => {
    setUa(IOS_SAFARI, false)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    expect(result.current.status).toBe('ios')
  })

  it('is installed on iOS when launched from the home screen (navigator.standalone)', () => {
    setUa(IOS_SAFARI, true)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    expect(result.current.status).toBe('installed')
  })

  it('does not show the Safari hint in other iOS browsers', () => {
    setUa(IOS_CHROME, false)
    stubDisplayMode(false)
    const { result } = renderHook(() => useInstallPrompt())
    expect(result.current.status).toBe('unavailable')
  })

  it('removes its listeners on unmount', () => {
    setUa(ANDROID_CHROME)
    stubDisplayMode(false)
    const remove = vi.spyOn(window, 'removeEventListener')
    const { unmount } = renderHook(() => useInstallPrompt())
    unmount()
    const removed = remove.mock.calls.map(([name]) => name)
    expect(removed).toContain('beforeinstallprompt')
    expect(removed).toContain('appinstalled')
  })
})
