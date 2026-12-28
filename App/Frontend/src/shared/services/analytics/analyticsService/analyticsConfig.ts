/** Subset of `import.meta.env` the analytics layer reads. */
export interface AnalyticsEnv {
  PROD?: boolean
  VITE_ANALYTICS_ENABLED?: string
  VITE_ANALYTICS_WEBSITE_ID?: string
  VITE_ANALYTICS_SCRIPT_URL?: string
}

/** Validated configuration that switches tracking on. */
export interface AnalyticsConfig {
  websiteId: string
  scriptUrl: string
}

const WEBSITE_ID_PATTERN = /^[A-Za-z0-9-]{8,64}$/

/**
 * Accepts a same-origin absolute path (`/analytics/script.js`) or an https URL; never protocol-relative or http.
 * @param url - Candidate script URL.
 * @returns Whether the URL may be used as tracker script source.
 */
function isAcceptableScriptUrl(url: string): boolean {
  return (url.startsWith('/') && !url.startsWith('//')) || url.startsWith('https://')
}

/**
 * Resolves the analytics configuration from build-time env variables.
 *
 * Tracking is off unless this is a production build, `VITE_ANALYTICS_ENABLED` is exactly
 * `true`, and both a plausible website id and an acceptable script URL are set. Any other
 * combination yields `null`, which makes the whole analytics layer a no-op: no script tag,
 * no network.
 * @param env - Environment to read (defaults to `import.meta.env` at the call site).
 * @returns The configuration, or `null` when tracking must stay off.
 */
export function readAnalyticsConfig(env: AnalyticsEnv): AnalyticsConfig | null {
  if (!env.PROD || env.VITE_ANALYTICS_ENABLED !== 'true') return null
  const websiteId = env.VITE_ANALYTICS_WEBSITE_ID?.trim() ?? ''
  const scriptUrl = env.VITE_ANALYTICS_SCRIPT_URL?.trim() ?? ''
  if (!WEBSITE_ID_PATTERN.test(websiteId) || !isAcceptableScriptUrl(scriptUrl)) return null
  return { websiteId, scriptUrl }
}
