import { describe, expect, it } from 'vitest'
import { buildProfilePayload } from './profilePayload'

describe('buildProfilePayload', () => {
  it('returns null when nothing changed', () => {
    expect(buildProfilePayload({ email: ' me@example.com ', current_password: 'x' }, 'me@example.com')).toBeNull()
  })

  it('sends only the changed email, trimmed', () => {
    expect(buildProfilePayload({ email: ' new@example.com ', current_password: 'x' }, 'me@example.com')).toEqual({
      current_password: 'x',
      email: 'new@example.com',
    })
  })

  it('sends only the password when the email is unchanged', () => {
    expect(
      buildProfilePayload(
        { email: 'me@example.com', password: 'NewPass123!', confirm_password: 'NewPass123!', current_password: 'x' },
        'me@example.com'
      )
    ).toEqual({ current_password: 'x', password: 'NewPass123!' })
  })
})
