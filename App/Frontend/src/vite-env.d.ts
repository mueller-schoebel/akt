/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_API_TIMEOUT: string
  readonly VITE_APP_NAME: string
  readonly VITE_APP_VERSION: string
  readonly VITE_PRODUCTION_URL?: string
  /** Usability tracking (AT-267): off unless `'true'` in a production build. */
  readonly VITE_ANALYTICS_ENABLED?: string
  readonly VITE_ANALYTICS_WEBSITE_ID?: string
  readonly VITE_ANALYTICS_SCRIPT_URL?: string
  /** Service-worker kill switch (AT-287): `'true'` serves a self-unregistering /sw.js. */
  readonly VITE_SW_KILL_SWITCH?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

interface Window {
  /** Set by `/runtime-config.js` before the bundle runs; written at container start (#72). */
  __RUNTIME_CONFIG__?: Partial<ImportMetaEnv>
}

/** One half of a locale file, built by `vite-plugins/localeParts.ts` (#64). */
declare module 'virtual:locales/*' {
  const texts: Record<string, unknown>
  export default texts
}
