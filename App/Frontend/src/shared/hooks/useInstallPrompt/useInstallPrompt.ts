import { useCallback, useEffect, useState } from 'react'

/** Chromium's non-standard `beforeinstallprompt` event. */
interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

/**
 * Where the app stands regarding installation:
 * `installed` (already running as an app), `available` (browser offers a native
 * prompt), `ios` (Safari: only the manual "Add to Home Screen" route exists) or
 * `unavailable` (nothing to offer).
 */
export type InstallStatus = 'unavailable' | 'available' | 'ios' | 'installed'

/** Result of asking for installation. */
export type InstallOutcome = 'accepted' | 'dismissed' | 'unavailable'

/** Return value of {@link useInstallPrompt}. */
export interface InstallPromptResult {
  /** Current installation state. */
  status: InstallStatus
  /** Opens the native install dialog (only meaningful while `status === 'available'`). */
  promptInstall: () => Promise<InstallOutcome>
}

/**
 * Whether the app already runs as an installed app (display-mode standalone,
 * or iOS' `navigator.standalone`).
 * @returns True when launched from the home screen / app window.
 */
const isStandalone = (): boolean =>
  (typeof window.matchMedia === 'function' &&
    window.matchMedia('(display-mode: standalone)').matches) ||
  (navigator as Navigator & { standalone?: boolean }).standalone === true

/**
 * Whether this is iOS/iPadOS Safari (other iOS browsers are excluded: the
 * hint is written for Safari's share sheet).
 * @returns True on iOS Safari.
 */
const isIosSafari = (): boolean => {
  const ua = navigator.userAgent
  const ios =
    /iPad|iPhone|iPod/.test(ua) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  return ios && /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS|OPiOS/.test(ua)
}

/**
 * Tracks PWA installability (AT-286). Captures Chromium's
 * `beforeinstallprompt` (and suppresses the mini-infobar so the app controls
 * when to ask), follows `appinstalled`, and detects iOS Safari where only a
 * manual hint is possible. No service worker is involved (AT-287).
 * @returns The install status and a function that opens the native prompt.
 */
export function useInstallPrompt(): InstallPromptResult {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null)
  const [installed, setInstalled] = useState<boolean>(isStandalone)

  useEffect(() => {
    /**
     * Keeps the event so the prompt can be shown from a user gesture later.
     * @param event - The browser's install-prompt event.
     */
    const onBeforeInstall = (event: Event) => {
      event.preventDefault()
      setDeferred(event as BeforeInstallPromptEvent)
    }
    /** Marks the app installed and drops the stale event. */
    const onInstalled = () => {
      setDeferred(null)
      setInstalled(true)
    }
    window.addEventListener('beforeinstallprompt', onBeforeInstall)
    window.addEventListener('appinstalled', onInstalled)
    return () => {
      window.removeEventListener('beforeinstallprompt', onBeforeInstall)
      window.removeEventListener('appinstalled', onInstalled)
    }
  }, [])

  const promptInstall = useCallback(async (): Promise<InstallOutcome> => {
    if (!deferred) return 'unavailable'
    await deferred.prompt()
    const { outcome } = await deferred.userChoice
    // A captured event can only be used once, accepted or not.
    setDeferred(null)
    return outcome
  }, [deferred])

  let status: InstallStatus = 'unavailable'
  if (installed) status = 'installed'
  else if (deferred) status = 'available'
  else if (isIosSafari()) status = 'ios'

  return { status, promptInstall }
}
