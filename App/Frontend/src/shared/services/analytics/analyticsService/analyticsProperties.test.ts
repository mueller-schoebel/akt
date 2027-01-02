import { afterEach, describe, expect, it, vi } from 'vitest'
import { EVENT_CATALOG, PROPERTY_VALUES } from './analyticsCatalog'
import { sanitizeEventProps, sanitizePagePath } from './analyticsProperties'
import { toCountBucket } from './analyticsBuckets'

afterEach(() => vi.restoreAllMocks())

describe('sanitizeEventProps', () => {
  it('passes allowed properties unchanged', () => {
    expect(sanitizeEventProps('form_opened', { form: 'items', mode: 'edit' })).toEqual({
      form: 'items',
      mode: 'edit',
    })
  })

  it('rejects unknown events', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(sanitizeEventProps('customer_Max_Mustermann_opened', {})).toBeNull()
  })

  it.each([
    ['name', 'Erika Mustermann'],
    ['winning_number', '12345'],
    ['email', 'a@b.example.com'],
    ['id', 42],
  ])('drops property "%s" not allowed for the event', (key, value) => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(sanitizeEventProps('draw_started', { is_rerun: true, [key]: value })).toEqual({
      is_rerun: true,
    })
  })

  it('drops e-mail-like, overlong and out-of-set values', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(sanitizeEventProps('form_opened', { form: 'a@b.example.com', mode: 'create' })).toEqual({
      mode: 'create',
    })
    expect(sanitizeEventProps('form_opened', { form: 'x'.repeat(200) })).toEqual({})
    expect(sanitizeEventProps('form_opened', { form: 'secret_org' })).toEqual({})
  })

  it('accepts only buckets, never raw numbers', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(sanitizeEventProps('list_page_changed', { list: 'items', page_bucket: '4-10' })).toEqual(
      { list: 'items', page_bucket: '4-10' }
    )
    expect(sanitizeEventProps('list_page_changed', { list: 'items', page_bucket: 7 })).toEqual({
      list: 'items',
    })
    expect(sanitizeEventProps('list_page_changed', { list: 'items', page_bucket: '7' })).toEqual({
      list: 'items',
    })
  })

  it('accepts dot-namespaced error codes but rejects raw messages', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(sanitizeEventProps('draw_failed', { error_code: 'draw.already_exists' })).toEqual({
      error_code: 'draw.already_exists',
    })
    for (const bad of ['Draw already exists for 2026', 'user@example.org', 'nodots', 'a.B c']) {
      expect(sanitizeEventProps('draw_failed', { error_code: bad })).toEqual({})
    }
  })

  it('warns without echoing the rejected value, and never throws', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(() =>
      sanitizeEventProps('draw_failed', { error_code: 'Max Mustermann hat 123' })
    ).not.toThrow()
    expect(warn.mock.calls.join(' ')).not.toContain('Mustermann')
  })
})

describe('api_error properties (AT-269)', () => {
  it('passes error_code and a known status class, drops message/status leaks', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(
      sanitizeEventProps('api_error', {
        error_code: 'user.username_exists',
        status_class: '409',
        message: 'Username Max exists',
        url: '/api/users/42',
      })
    ).toEqual({ error_code: 'user.username_exists', status_class: '409' })
    expect(sanitizeEventProps('api_error', { error_code: 'a.b', status_class: '418' })).toEqual({
      error_code: 'a.b',
    })
  })
})

describe('catalog against the prohibition list', () => {
  it('has only snake_case event names of at most 40 characters', () => {
    for (const name of Object.keys(EVENT_CATALOG)) {
      expect(name).toMatch(/^[a-z]+(_[a-z]+)+$/)
      expect(name.length).toBeLessThanOrEqual(40)
    }
  })

  it('allows no property that could carry forbidden data', () => {
    const forbidden = /name$|email|phone|address|number$|id$|token|secret|text|search|message/
    const keys = [...Object.keys(PROPERTY_VALUES), 'error_code']
    for (const key of keys) expect(key).not.toMatch(forbidden)
  })

  it('has no closed-set value that looks like an e-mail or is long', () => {
    for (const values of Object.values(PROPERTY_VALUES)) {
      for (const v of values) {
        if (typeof v === 'string') {
          expect(v).not.toContain('@')
          expect(v.length).toBeLessThanOrEqual(32)
        }
      }
    }
  })
})

describe('sanitizePagePath', () => {
  it('keeps known route patterns and strips query/hash', () => {
    expect(sanitizePagePath('/draw')).toBe('/draw')
    expect(sanitizePagePath('/items?search=Max#top')).toBe('/items')
  })

  it('rejects ids, claim secrets and unknown paths', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    expect(sanitizePagePath('/items/42')).toBeNull()
    expect(sanitizePagePath('/claim/abcdef')).toBeNull()
  })
})

describe('toCountBucket', () => {
  it.each([
    [0, '0'],
    [-1, '0'],
    [NaN, '0'],
    [1, '1-3'],
    [3, '1-3'],
    [4, '4-10'],
    [10, '4-10'],
    [11, '11-50'],
    [50, '11-50'],
    [51, '>50'],
    [9999, '>50'],
  ])('maps %s to %s', (n, bucket) => {
    expect(toCountBucket(n)).toBe(bucket)
  })
})
