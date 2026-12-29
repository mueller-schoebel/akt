import { useCallback, useEffect, useState } from 'react'
import { getRuntimeEnv } from '@shared/utils/runtimeEnv'

/** How often a long-running tab asks the server for a new /sw.js (1 h). */
export const SW_UPDATE_CHECK_INTERVAL_MS = 60 * 60 * 1000

/** Options of {@link useServiceWorkerUpdate} (defaults come from the Vite and runtime env). */
export interface ServiceWorkerUpdateOptions {
  /** Register at all (default: production builds only). */
  enabled?: boolean
  /** Kill switch: unregister every worker instead of registering (default: `VITE_SW_KILL_SWITCH`). */
  killSwitch?: boolean
}

/** Return value of {@link useServiceWorkerUpdate}. */
export interface ServiceWorkerUpdateResult {
  /** A new version is installed and waits for the user's go. */
  updateAvailable: boolean
  /** Activates the waiting version and reloads the page once it has taken over. */
  applyUpdate: () => void
}

/**
 * Registers the admin service worker (AT-287) and reports when a new version is
 * waiting. The new worker is never activated silently (no auto `skipWaiting`), so a
 * draw in progress is not interrupted: the user decides when to reload.
 * Disabled in dev and tests (`import.meta.env.PROD` is false there).
 * @param options - Overrides for `enabled` / `killSwitch` (used by tests).
 * @returns Whether an update waits, and the action to apply it.
 */
export function useServiceWorkerUpdate(
  options: ServiceWorkerUpdateOptions = {}
): ServiceWorkerUpdateResult {
  const enabled = options.enabled ?? import.meta.env.PROD
  const killSwitch = options.killSwitch ?? getRuntimeEnv().VITE_SW_KILL_SWITCH === 'true'
  const [waiting, setWaiting] = useState<ServiceWorker | null>(null)

  useEffect(() => {
    if (!enabled || !('serviceWorker' in navigator)) return
    const container = navigator.serviceWorker
    if (killSwitch) {
      void container
        .getRegistrations()
        .then((regs) => Promise.all(regs.map((reg) => reg.unregister())))
      return
    }
    let cancelled = false
    let timer: ReturnType<typeof setInterval> | undefined

    /**
     * Marks a worker as waiting, but only when it replaces an active one
     * (the very first install needs no prompt).
     * @param worker - The installed worker.
     */
    const offer = (worker: ServiceWorker | null) => {
      if (!cancelled && worker && container.controller) setWaiting(worker)
    }

    container
      .register('/sw.js', { scope: '/' })
      .then((reg) => {
        if (cancelled) return
        offer(reg.waiting)
        reg.addEventListener('updatefound', () => {
          const installing = reg.installing
          installing?.addEventListener('statechange', () => {
            if (installing.state === 'installed') offer(installing)
          })
        })
        timer = setInterval(
          () => void reg.update().catch(() => undefined),
          SW_UPDATE_CHECK_INTERVAL_MS
        )
      })
      .catch(() => undefined) // No worker is fine: the app works without one.

    return () => {
      cancelled = true
      if (timer) clearInterval(timer)
    }
  }, [enabled, killSwitch])

  const applyUpdate = useCallback(() => {
    if (!waiting) return
    navigator.serviceWorker.addEventListener('controllerchange', () => window.location.reload(), {
      once: true,
    })
    waiting.postMessage({ type: 'SKIP_WAITING' })
  }, [waiting])

  return { updateAvailable: waiting !== null, applyUpdate }
}
