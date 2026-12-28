import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createAnalyticsService } from './analyticsService'
import { readAnalyticsConfig } from './analyticsConfig'

const CONFIG = {
  websiteId: '11111111-2222-3333-4444-555555555555',
  scriptUrl: '/analytics/script.js',
}
const scriptTags = () => document.querySelectorAll('script[data-website-id]')

function installUmami() {
  const track = vi.fn()
  window.umami = { track }
  return track
}

beforeEach(() => {
  document.head.innerHTML = ''
  delete window.umami
})
afterEach(() => {
  vi.restoreAllMocks()
})

describe('analyticsService when disabled (no config)', () => {
  it('injects no script and makes no network call', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
    const beacon = vi.fn()
    Object.defineProperty(navigator, 'sendBeacon', { value: beacon, configurable: true })
    const service = createAnalyticsService(null)

    service.trackEvent('draw_started', { is_rerun: false })
    service.trackPageView('/draw')

    expect(scriptTags()).toHaveLength(0)
    expect(fetchSpy).not.toHaveBeenCalled()
    expect(beacon).not.toHaveBeenCalled()
  })

  it('still warns about invalid properties in dev', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    createAnalyticsService(null).trackEvent('draw_failed', { error_code: 'oops' } as never)
    expect(warn).toHaveBeenCalled()
  })
})

describe('analyticsService when enabled', () => {
  it('lazily injects one privacy-hardened script and flushes queued events on load', () => {
    const service = createAnalyticsService(CONFIG)
    expect(scriptTags()).toHaveLength(0)

    service.trackEvent('draw_started', { is_rerun: true })
    service.trackEvent('draw_completed', { is_rerun: true })

    const tags = scriptTags()
    expect(tags).toHaveLength(1)
    const script = tags[0] as HTMLScriptElement
    expect(script.getAttribute('src')).toBe('/analytics/script.js')
    expect(script.dataset.websiteId).toBe(CONFIG.websiteId)
    expect(script.dataset.autoTrack).toBe('false')
    expect(script.dataset.doNotTrack).toBe('true')
    expect(script.dataset.excludeSearch).toBe('true')
    expect(script.dataset.excludeHash).toBe('true')

    const track = installUmami()
    script.onload?.(new Event('load'))
    expect(track).toHaveBeenCalledTimes(2)
    expect(track).toHaveBeenNthCalledWith(1, 'draw_started', { is_rerun: true })
  })

  it('calls umami.track directly once the tracker is available', () => {
    const track = installUmami()
    createAnalyticsService(CONFIG).trackEvent('form_opened', { form: 'items', mode: 'create' })
    expect(track).toHaveBeenCalledWith('form_opened', { form: 'items', mode: 'create' })
    expect(scriptTags()).toHaveLength(0)
  })

  it('sends prop-less events without a data object', () => {
    const track = installUmami()
    createAnalyticsService(CONFIG).trackEvent('export_menu_opened')
    expect(track).toHaveBeenCalledWith('export_menu_opened', {})
  })

  it('reports pageviews with the route pattern as url and strips query/hash', () => {
    const track = installUmami()
    createAnalyticsService(CONFIG).trackPageView('/items?q=Max#x' as never)
    const payload = track.mock.calls[0][0] as (p: object) => object
    expect(payload({ title: 'T' })).toEqual({ title: 'T', url: '/items' })
  })

  it('drops pageviews for unknown paths', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    const track = installUmami()
    createAnalyticsService(CONFIG).trackPageView('/items/42' as never)
    expect(track).not.toHaveBeenCalled()
  })

  it('drops PII-looking and unbucketed values but still sends the event', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    const track = installUmami()
    createAnalyticsService(CONFIG).trackEvent('form_validation_failed', {
      form: 'customers',
      fields_invalid_bucket: 3,
      email: 'max@example.org',
    } as never)
    expect(track).toHaveBeenCalledWith('form_validation_failed', { form: 'customers' })
    expect(warn).toHaveBeenCalledTimes(2)
  })

  it('does not send anything while suppressed (demo organization)', () => {
    const track = installUmami()
    const service = createAnalyticsService(CONFIG)
    service.setSuppressed(true)
    service.trackEvent('draw_started', { is_rerun: false })
    service.setSuppressed(false)
    service.trackEvent('draw_started', { is_rerun: false })
    expect(track).toHaveBeenCalledTimes(1)
  })

  it('gives up silently when the script fails to load', () => {
    const service = createAnalyticsService(CONFIG)
    service.trackEvent('draw_started', { is_rerun: false })
    const script = scriptTags()[0] as HTMLScriptElement
    script.onerror?.(new Event('error'))
    service.trackEvent('draw_started', { is_rerun: false })
    expect(scriptTags()).toHaveLength(1)
  })
})

describe('readAnalyticsConfig', () => {
  const full = {
    PROD: true,
    VITE_ANALYTICS_ENABLED: 'true',
    VITE_ANALYTICS_WEBSITE_ID: CONFIG.websiteId,
    VITE_ANALYTICS_SCRIPT_URL: '/analytics/script.js',
  }

  it('returns the config only when everything is set in a production build', () => {
    expect(readAnalyticsConfig(full)).toEqual(CONFIG)
  })

  it.each([
    ['not a production build', { ...full, PROD: false }],
    ['flag not "true"', { ...full, VITE_ANALYTICS_ENABLED: '1' }],
    ['missing website id', { ...full, VITE_ANALYTICS_WEBSITE_ID: '' }],
    ['missing script url', { ...full, VITE_ANALYTICS_SCRIPT_URL: undefined }],
    ['http script url', { ...full, VITE_ANALYTICS_SCRIPT_URL: 'http://x.example/s.js' }],
    ['protocol-relative url', { ...full, VITE_ANALYTICS_SCRIPT_URL: '//x.example/s.js' }],
    ['empty env', {}],
  ])('is off for %s', (_label, env) => {
    expect(readAnalyticsConfig(env)).toBeNull()
  })

  it('accepts an https script URL', () => {
    const url = 'https://akt.example.org/analytics/script.js'
    expect(readAnalyticsConfig({ ...full, VITE_ANALYTICS_SCRIPT_URL: url })?.scriptUrl).toBe(url)
  })
})
