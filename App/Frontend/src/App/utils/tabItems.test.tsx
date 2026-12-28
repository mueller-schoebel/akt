import { describe, it, expect } from 'vitest'
import type { TFunction } from 'i18next'
import { getTabItems } from './tabItems'

const t = ((key: string, fallback?: string) => fallback ?? key) as TFunction

describe('getTabItems', () => {
  it('includes the Benutzer (users) tab for an admin in a regular organization', () => {
    const items = getTabItems(t, 'admin', false)

    expect(items.some((item) => item.key === 'users')).toBe(true)
  })

  it('excludes the Benutzer (users) tab for an admin in the shared demo org', () => {
    const items = getTabItems(t, 'admin', true)

    expect(items.some((item) => item.key === 'users')).toBe(false)
  })

  it('excludes the Benutzer (users) tab for a non-admin regardless of demo org state', () => {
    const items = getTabItems(t, 'user', false)

    expect(items.some((item) => item.key === 'users')).toBe(false)
  })

  it('includes the Benutzer (users) tab for an admin when isDemoOrg is omitted (defaults falsy)', () => {
    const items = getTabItems(t, 'admin')

    expect(items.some((item) => item.key === 'users')).toBe(true)
  })

  it('includes the dashboard tab for an admin, even in the shared demo org', () => {
    const items = getTabItems(t, 'admin', true)

    expect(items.some((item) => item.key === 'dashboard')).toBe(true)
  })

  it('excludes the dashboard tab for a non-admin', () => {
    const items = getTabItems(t, 'user', false)

    expect(items.some((item) => item.key === 'dashboard')).toBe(false)
  })

  it('includes the demo-calendar-clock tab for an admin in the shared demo org', () => {
    const items = getTabItems(t, 'admin', true)

    expect(items.some((item) => item.key === 'demo-calendar-clock')).toBe(true)
  })

  it('excludes the demo-calendar-clock tab for an admin in a regular organization', () => {
    const items = getTabItems(t, 'admin', false)

    expect(items.some((item) => item.key === 'demo-calendar-clock')).toBe(false)
  })

  it('excludes the demo-calendar-clock tab for a non-admin in the shared demo org', () => {
    const items = getTabItems(t, 'user', true)

    expect(items.some((item) => item.key === 'demo-calendar-clock')).toBe(false)
  })

  it('includes the demo-calendar-clock tab for a demo visitor in the shared demo org', () => {
    const keys = getTabItems(t, 'demo', true).map((item) => item.key)

    expect(keys).toContain('demo-calendar-clock')
    expect(keys).not.toContain('dashboard')
    expect(keys).not.toContain('users')
    expect(keys).not.toContain('settings')
  })

  it('excludes the demo-calendar-clock tab for a demo role outside the demo org', () => {
    const items = getTabItems(t, 'demo', false)

    expect(items.some((item) => item.key === 'demo-calendar-clock')).toBe(false)
  })
})

describe('getTabItems - feature permission filtering (AT-166)', () => {
  it('includes feature-gated tabs for an admin regardless of permissions', () => {
    const items = getTabItems(t, 'admin', false, [])

    expect(items.some((item) => item.key === 'customers')).toBe(true)
    expect(items.some((item) => item.key === 'donators')).toBe(true)
    expect(items.some((item) => item.key === 'items')).toBe(true)
    expect(items.some((item) => item.key === 'draw')).toBe(true)
  })

  it('excludes feature-gated tabs for a non-admin without grants', () => {
    const items = getTabItems(t, 'user', false, [])

    expect(items.some((item) => item.key === 'customers')).toBe(false)
    expect(items.some((item) => item.key === 'donators')).toBe(false)
    expect(items.some((item) => item.key === 'items')).toBe(false)
    expect(items.some((item) => item.key === 'draw')).toBe(false)
  })

  it('includes only the granted feature tabs for a non-admin', () => {
    const items = getTabItems(t, 'user', false, ['items:read', 'draws:read', 'draws:write'])

    expect(items.some((item) => item.key === 'items')).toBe(true)
    expect(items.some((item) => item.key === 'draw')).toBe(true)
    expect(items.some((item) => item.key === 'customers')).toBe(false)
    expect(items.some((item) => item.key === 'donators')).toBe(false)
  })

  it('shows a tab for a read-only grant', () => {
    const items = getTabItems(t, 'user', false, ['donors:read'])

    expect(items.some((item) => item.key === 'donators')).toBe(true)
  })

  it('never shows user management to a non-admin, whatever their grants', () => {
    const allWrite = ['items', 'customers', 'donors', 'draws', 'reports', 'analytics'].flatMap(
      (f) => [`${f}:read`, `${f}:write`]
    )
    expect(getTabItems(t, 'user', false, allWrite).some((i) => i.key === 'users')).toBe(false)
    expect(getTabItems(t, 'admin', false, []).some((i) => i.key === 'users')).toBe(true)
  })

  it('always includes the ungated home tab', () => {
    const items = getTabItems(t, 'user', false, [])

    expect(items.some((item) => item.key === 'home')).toBe(true)
  })
})
