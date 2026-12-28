import { describe, expect, it } from 'vitest'
import { buildPrecacheList, OFFLINE_URL, strategyFor } from './swStrategy'

const origin = 'https://akt.example.de'
const precached = new Set(['/assets/index-abc123.js', OFFLINE_URL])
const get = (path: string, mode = 'cors') => ({ url: origin + path, method: 'GET', mode })

describe('strategyFor (AT-287)', () => {
  it.each([
    '/api/items',
    '/api/auth/login',
    '/api/auth/refresh',
    '/api/auth/logout',
    '/api/organizations/2/switch',
    '/analytics/script.js',
    '/health',
  ])('never intercepts %s (network only, not cached)', (path) => {
    expect(strategyFor(get(path), origin, precached)).toBe('network')
    expect(strategyFor(get(path, 'navigate'), origin, precached)).toBe('network')
  })

  it('never intercepts non-GET requests, even for precached paths', () => {
    for (const method of ['POST', 'PUT', 'PATCH', 'DELETE']) {
      expect(
        strategyFor(
          { url: origin + '/assets/index-abc123.js', method, mode: 'cors' },
          origin,
          precached
        )
      ).toBe('network')
    }
  })

  it('never intercepts cross-origin requests', () => {
    expect(
      strategyFor(
        { url: 'https://cdn.other.de/assets/index-abc123.js', method: 'GET', mode: 'cors' },
        origin,
        precached
      )
    ).toBe('network')
  })

  it('handles page navigations network-first (offline fallback)', () => {
    expect(strategyFor(get('/', 'navigate'), origin, precached)).toBe('navigation')
    expect(strategyFor(get('/items?year=2026', 'navigate'), origin, precached)).toBe('navigation')
  })

  it('serves precached hashed assets cache-first and leaves everything else alone', () => {
    expect(strategyFor(get('/assets/index-abc123.js'), origin, precached)).toBe('cache-first')
    expect(strategyFor(get('/assets/other-zzz.js'), origin, precached)).toBe('network')
    expect(strategyFor(get('/index.html'), origin, precached)).toBe('network')
  })

  it('does not treat look-alike paths as API', () => {
    expect(strategyFor(get('/apiary', 'navigate'), origin, precached)).toBe('navigation')
  })
})

describe('buildPrecacheList', () => {
  it('keeps hashed assets plus extras, drops HTML, maps and the worker', () => {
    expect(
      buildPrecacheList(
        [
          'index.html',
          'sw.js',
          'assets/index-a1.js',
          'assets/index-a1.js.map',
          'assets/inter-b2.woff2',
        ],
        [OFFLINE_URL, '/icon-192.png']
      )
    ).toEqual(['/assets/index-a1.js', '/assets/inter-b2.woff2', '/icon-192.png', OFFLINE_URL])
  })
})
