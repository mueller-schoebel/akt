import { getRuntimeEnv } from '@shared/utils/runtimeEnv'
import { readAnalyticsConfig } from './analyticsConfig'
import type { AnalyticsConfig } from './analyticsConfig'
import { sanitizeEventProps, sanitizePagePath } from './analyticsProperties'
import type { EventArgs, EventName, PagePath } from './analyticsCatalog'

/** Minimal surface of the Umami tracker (`window.umami`) this app relies on. */
interface UmamiTracker {
  track: (
    eventOrPayload: string | ((props: Record<string, unknown>) => Record<string, unknown>),
    data?: Record<string, string | boolean>
  ) => void
}

declare global {
  interface Window {
    umami?: UmamiTracker
  }
}

/** Events recorded before the tracker script finished loading are kept up to this many. */
const MAX_QUEUED = 50

/** Public API of the analytics layer. */
export interface AnalyticsService {
  trackEvent: <N extends EventName>(name: N, ...args: EventArgs<N>) => void
  trackPageView: (path: PagePath) => void
  setSuppressed: (suppressed: boolean) => void
}

/**
 * Creates the analytics layer around an (optional) Umami configuration.
 *
 * With `config === null` (the default: flag off, dev, tests) every call is a no-op that never
 * touches the DOM or the network. With a config, the tracker script is injected lazily on the
 * first tracked call, with autocapture and search/hash capture disabled and Do-Not-Track honored
 * (`data-auto-track=false`, `data-exclude-search/hash=true`, `data-do-not-track=true`). Umami in
 * this mode uses no cookies and no localStorage. Every call is validated against the allowlist
 * in `analyticsCatalog` first, even while disabled, so mistakes surface as dev warnings.
 * @param config - Resolved configuration, or `null` to keep tracking off.
 * @returns The `trackEvent` / `trackPageView` API plus a suppression switch.
 */
export function createAnalyticsService(config: AnalyticsConfig | null): AnalyticsService {
  let queue: Array<(umami: UmamiTracker) => void> = []
  let scriptState: 'idle' | 'loading' | 'failed' = 'idle'
  let suppressed = false

  /** Runs queued calls once `window.umami` exists. */
  const flush = (): void => {
    const umami = window.umami
    if (!umami) return
    const pending = queue
    queue = []
    pending.forEach((send) => send(umami))
  }

  /** Gives up silently when the tracker script cannot be loaded. */
  const onLoadError = (): void => {
    scriptState = 'failed'
    queue = []
  }

  /**
   * Injects the tracker script once; a load failure permanently disables sending.
   * @param cfg - Active configuration.
   */
  const loadScript = (cfg: AnalyticsConfig): void => {
    if (scriptState !== 'idle') return
    scriptState = 'loading'
    const script = document.createElement('script')
    script.defer = true
    script.src = cfg.scriptUrl
    script.dataset.websiteId = cfg.websiteId
    script.dataset.autoTrack = 'false'
    script.dataset.doNotTrack = 'true'
    script.dataset.excludeSearch = 'true'
    script.dataset.excludeHash = 'true'
    script.onload = flush
    script.onerror = onLoadError
    document.head.appendChild(script)
  }

  /**
   * Delivers a call to the tracker, or queues it until the script is ready.
   * @param send - Call to run against the tracker.
   */
  const deliver = (send: (umami: UmamiTracker) => void): void => {
    if (!config || suppressed || scriptState === 'failed') return
    if (window.umami) {
      send(window.umami)
      return
    }
    if (queue.length < MAX_QUEUED) queue.push(send)
    loadScript(config)
  }

  /**
   * Validates and sends one event.
   * @param name - Event name from the catalog.
   * @param args - The event's allowlisted properties (none for prop-less events).
   */
  const trackEvent: AnalyticsService['trackEvent'] = (name, ...args) => {
    const props = sanitizeEventProps(name, args[0] as Record<string, unknown> | undefined)
    if (props) deliver((umami) => umami.track(name, props))
  }

  /**
   * Validates and sends a virtual pageview.
   * @param path - Route pattern, e.g. `/items`.
   */
  const trackPageView = (path: PagePath): void => {
    const url = sanitizePagePath(path)
    if (url) deliver((umami) => umami.track((base) => ({ ...base, url })))
  }

  /**
   * Switches delivery off (e.g. demo organization) or back on.
   * @param value - Whether to suppress all tracking.
   */
  const setSuppressed = (value: boolean): void => {
    suppressed = value
  }

  return { trackEvent, trackPageView, setSuppressed }
}

/** App-wide instance, configured from the runtime env (off unless explicitly enabled in production). */
export const analyticsService = createAnalyticsService(readAnalyticsConfig(getRuntimeEnv()))
