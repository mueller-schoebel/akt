import { afterEach, describe, expect, it, vi } from 'vitest'
import { getEnvConfig } from './index'
import { getRuntimeEnv } from './runtimeEnv'

afterEach(() => {
  delete window.__RUNTIME_CONFIG__
  vi.unstubAllEnvs()
})

describe('runtime configuration (#72)', () => {
  it('prefers the value of the running container over the one of the build', () => {
    vi.stubEnv('VITE_PRODUCTION_URL', 'https://build.example.test')
    window.__RUNTIME_CONFIG__ = {
      VITE_API_BASE_URL: 'https://runtime.example.test',
      VITE_API_TIMEOUT: '2500',
      VITE_APP_VERSION: '9.9.9',
      VITE_PRODUCTION_URL: 'https://prod.example.test',
    }
    expect(getEnvConfig()).toMatchObject({
      apiBaseUrl: 'https://runtime.example.test',
      apiTimeout: 2500,
      appVersion: '9.9.9',
      productionUrl: 'https://prod.example.test',
    })
  })

  it('falls back to the build environment without a runtime configuration (dev, preview, E2E)', () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://build.example.test')
    expect(getEnvConfig().apiBaseUrl).toBe('https://build.example.test')
    window.__RUNTIME_CONFIG__ = {}
    expect(getEnvConfig().apiBaseUrl).toBe('https://build.example.test')
  })

  it('uses the same origin when neither names an API URL outside dev, never localhost', () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    vi.stubEnv('DEV', false)
    expect(getEnvConfig().apiBaseUrl).toBe('')
  })

  it('exposes the raw VITE_* values, e.g. for analytics', () => {
    window.__RUNTIME_CONFIG__ = { VITE_ANALYTICS_ENABLED: 'true' }
    expect(getRuntimeEnv().VITE_ANALYTICS_ENABLED).toBe('true')
  })
})
