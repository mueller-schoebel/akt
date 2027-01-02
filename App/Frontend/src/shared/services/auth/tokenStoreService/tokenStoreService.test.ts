import { describe, it, expect, beforeEach } from 'vitest'
import { clearAccessToken, clearLegacyAuthStorage, getAccessToken, setAccessToken } from './tokenStoreService'

describe('tokenStore', () => {
  beforeEach(() => {
    clearAccessToken()
    localStorage.clear()
  })

  it('keeps the access token in memory only', () => {
    setAccessToken('abc')

    expect(getAccessToken()).toBe('abc')
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })

  it('clears the access token', () => {
    setAccessToken('abc')
    clearAccessToken()

    expect(getAccessToken()).toBeNull()
  })

  it('removes the legacy token and profile keys from localStorage but leaves other keys', () => {
    localStorage.setItem('access_token', 'old')
    localStorage.setItem('refresh_token', 'old')
    localStorage.setItem('user', '{"email":"a@b.example.com"}')
    localStorage.setItem('aktuelles_jahr', '2026')

    clearLegacyAuthStorage()

    expect(localStorage.getItem('access_token')).toBeNull()
    expect(localStorage.getItem('refresh_token')).toBeNull()
    expect(localStorage.getItem('user')).toBeNull()
    expect(localStorage.getItem('aktuelles_jahr')).toBe('2026')
  })
})
