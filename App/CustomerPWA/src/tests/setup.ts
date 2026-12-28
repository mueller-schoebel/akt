import '@testing-library/jest-dom'
import { afterAll, afterEach, beforeAll } from 'vitest'
import { cleanup } from '@testing-library/react'
import { server } from './mswServer'
import { resetAuthSessionForTests } from '../utils/authSession'
import { resetSessionRefreshForTests, resetRefreshRaceForTests } from '../utils/sessionRefresh'
import { resetSessionBootstrapForTests } from '../utils/sessionBootstrap'
import { resetAuthBroadcastForTests } from '../utils/authBroadcast'
import { resetProactiveRefreshForTests } from '../hooks/useAuthToken'

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))

// jsdom's own built-in `localStorage` doesn't reliably expose `.clear()` in
// this environment (HAP-36) — install a real, full mock instead of relying
// on it, mirroring App/Frontend/src/tests/setup.ts's localStorageMock.
const localStorageMock = (() => {
  let store: Record<string, string> = {}

  return {
    getItem: (key: string) => store[key] ?? null,
    setItem: (key: string, value: string) => {
      store[key] = value.toString()
    },
    removeItem: (key: string) => {
      delete store[key]
    },
    clear: () => {
      store = {}
    },
    get length() {
      return Object.keys(store).length
    },
    key: (index: number) => {
      const keys = Object.keys(store)
      return keys[index] ?? null
    },
  }
})()

Object.defineProperty(global, 'localStorage', {
  value: localStorageMock,
  writable: true,
})

afterEach(() => {
  cleanup()
  server.resetHandlers()
  localStorageMock.clear()
  // The customer session is module state (#996): reset it between tests.
  resetSessionBootstrapForTests()
  resetAuthBroadcastForTests()
  resetSessionRefreshForTests()
  resetRefreshRaceForTests()
  resetAuthSessionForTests()
  resetProactiveRefreshForTests()
  document.cookie.split('; ').forEach((entry) => {
    const name = entry.split('=')[0]
    if (name) document.cookie = `${name}=; Path=/; Max-Age=0`
  })
})

afterAll(() => server.close())
