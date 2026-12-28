import { describe, expect, it } from 'vitest'
import { colors } from './colors'
import { shadows } from './shadows'

/**
 * AT-290 safety net: the semantic tokens that replaced hardcoded literals must
 * keep exactly the old values, so light mode stays visually unchanged. When a
 * palette change is intended (AT-291/AT-292), update the expectations here.
 */
describe('color tokens (AT-290 value parity with former literals)', () => {
  const legacy: Record<string, string> = {
    surfaceSubtle: '#fafafa',
    surfaceMuted: '#f0f0f0',
    surfaceInfo: '#f0f5ff',
    surfaceHint: '#f9fafb',
    textEmphasis: '#374151',
    textSubtle: '#6b7280',
    textBody: '#4b5563',
    iconInactive: '#d1d5db',
    borderSubtle: '#f0f0f0',
    borderDefault: '#d9d9d9',
    borderHint: '#e5e7eb',
    statusSuccess: '#52c41a',
    roleAdmin: '#fbbf24',
    roleUser: '#34d399',
    navActiveIndicator: '#ffd54f',
    textOnDark: '#ffffff',
    textOnDarkStrong: 'rgba(255,255,255,0.9)',
    textOnDarkRegular: 'rgba(255, 255, 255, 0.85)',
    textOnDarkMuted: 'rgba(255, 255, 255, 0.65)',
    surfaceOnDarkSubtle: 'rgba(255, 255, 255, 0.08)',
    surfaceOnDarkActive: 'rgba(255, 255, 255, 0.12)',
    borderOnDark: 'rgba(255, 255, 255, 0.15)',
  }

  it.each(Object.entries(legacy))('%s keeps its previous value', (key, value) => {
    expect((colors as unknown as Record<string, string>)[key]).toBe(value)
  })

  it('reuses the success token for met password requirements (#10b981)', () => {
    expect(colors.success).toBe('#10b981')
  })

  it('panel shadow keeps the former auth card shadow', () => {
    expect(shadows.panel).toBe('0 20px 60px rgba(0, 0, 0, 0.08)')
  })
})
