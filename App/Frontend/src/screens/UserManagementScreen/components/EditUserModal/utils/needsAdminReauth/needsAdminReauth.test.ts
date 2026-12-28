import { describe, it, expect } from 'vitest'
import { adminTestUser } from '@/tests/staticAuthUsers'
import { needsAdminReauth } from './needsAdminReauth'

const admin = { ...adminTestUser, id: 7, email: 'a@example.com', role: 'admin' as const, is_active: true }
const plain = { ...admin, role: 'user' as const }

describe('needsAdminReauth', () => {
  it.each([
    ['no user', null, { role: 'admin' as const }, false],
    ['promotion', plain, { role: 'admin' as const }, true],
    ['plain user edit', plain, { role: 'user' as const, email: 'x@example.com', isActive: false }, false],
    ['unchanged admin', admin, { role: 'admin' as const, email: ' a@example.com ', isActive: true }, false],
    ['admin email change', admin, { email: 'b@example.com' }, true],
    ['demotion', admin, { role: 'user' as const }, true],
    ['deactivation', admin, { isActive: false }, true],
    ['reactivation', { ...admin, is_active: false }, { isActive: true }, true],
    ['inactive admin stays inactive', { ...admin, is_active: false }, { isActive: false }, false],
  ])('%s', (_label, user, values, expected) => {
    expect(needsAdminReauth(user, values)).toBe(expected)
  })
})
