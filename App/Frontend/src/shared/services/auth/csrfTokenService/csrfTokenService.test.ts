import { describe, it, expect, afterEach } from 'vitest'
import { csrfHeaders, getRefreshCsrfToken } from './csrfTokenService'

function clearCookie(): void {
  document.cookie = 'csrf_refresh_token=; path=/; max-age=0'
}

describe('csrfToken', () => {
  afterEach(clearCookie)

  it('returns null when there is no CSRF cookie (no session)', () => {
    expect(getRefreshCsrfToken()).toBeNull()
    expect(csrfHeaders()).toEqual({})
  })

  it('reads the double-submit token from the cookie among other cookies', () => {
    document.cookie = 'other=1; path=/'
    document.cookie = 'csrf_refresh_token=tok%2Fen; path=/'

    expect(getRefreshCsrfToken()).toBe('tok/en')
    expect(csrfHeaders()).toEqual({ 'X-CSRF-TOKEN': 'tok/en' })
    document.cookie = 'other=; path=/; max-age=0'
  })

  it('ignores the customer PWA CSRF cookie whose name ends with the admin name (#996)', () => {
    document.cookie = 'customer_csrf_refresh_token=customer; path=/'

    expect(getRefreshCsrfToken()).toBeNull()
    expect(csrfHeaders()).toEqual({})

    document.cookie = 'csrf_refresh_token=admin; path=/'
    expect(getRefreshCsrfToken()).toBe('admin')
    document.cookie = 'customer_csrf_refresh_token=; path=/; max-age=0'
  })
})
