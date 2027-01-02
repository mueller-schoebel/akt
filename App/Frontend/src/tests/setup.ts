import '@testing-library/jest-dom'
import { expect, beforeAll, afterEach, afterAll, vi } from 'vitest'
import { cleanup, configure } from '@testing-library/react'
import * as matchers from '@testing-library/jest-dom/matchers'
import React from 'react'
import { server } from './mswServer'
import { resetSession } from './sessionHelpers'
// Components are tested without the signed-in shell, which adds these texts in the app (#64).
import '@shared/i18n/appTexts'

// MSW 3 answers over a real socket, so a mocked response takes more ticks than before and
// waitFor/findBy's default of 1 s ran out in a loaded full run.
configure({ asyncUtilTimeout: 5000 })

// Erweitere expect mit jest-dom matchers
expect.extend(matchers)

// jsdom exposes ProgressEvent on `window`, but it isn't reliably bridged onto the bare global
// scope by the time this file's top-level code runs. MSW's node-side XMLHttpRequest interceptor
// (@mswjs/interceptors) references the bare global `ProgressEvent` directly when dispatching
// request lifecycle events, causing an intermittent unhandled "ProgressEvent is not defined"
// rejection whenever that code path fires. A same-shape fallback polyfill covers the case where
// even `window.ProgressEvent` isn't available yet at this point.
class ProgressEventPolyfill extends Event {
  readonly lengthComputable: boolean
  readonly loaded: number
  readonly total: number

  constructor(type: string, eventInitDict?: ProgressEventInit) {
    super(type, eventInitDict)
    this.lengthComputable = eventInitDict?.lengthComputable ?? false
    this.loaded = eventInitDict?.loaded ?? 0
    this.total = eventInitDict?.total ?? 0
  }
}

/**
 * Ensures a bare global `ProgressEvent` constructor is available for MSW's node XHR interceptor.
 */
function ensureProgressEventGlobal() {
  if (typeof globalThis.ProgressEvent === 'undefined') {
    globalThis.ProgressEvent =
      window.ProgressEvent ?? (ProgressEventPolyfill as unknown as typeof ProgressEvent)
  }
}

ensureProgressEventGlobal()

// Start MSW server before all tests
beforeAll(() => {
  // Re-assert after the jsdom environment is guaranteed fully initialized, in case the
  // top-level check above ran before `window.ProgressEvent` was ready.
  ensureProgressEventGlobal()
  server.listen({ onUnhandledFrame: 'error' })
})

// Clean up after all tests are done
// antd's Form ErrorList debounces its error state through
// @rc-component/util's useDelayState (setTimeout, 10ms when the error list
// empties, e.g. on unmount) and never cancels that timer on unmount. When a
// file's last test unmounts a form showing errors, the timer fired after
// vitest had torn down jsdom and surfaced as an unhandled
// "ReferenceError: window is not defined" that failed full runs (AT-330).
// Draining one macrotask past that debounce before teardown lets it land
// while `window` still exists. Bound to the library constant, not a guess.
const ANTD_FORM_ERROR_DEBOUNCE_MS = 10

afterAll(async () => {
  server.close()
  await new Promise((resolve) => setTimeout(resolve, ANTD_FORM_ERROR_DEBOUNCE_MS + 5))
})

// ============================================
// i18next Setup for Tests
// ============================================
import i18n from '@shared/i18n/i18n'

// Configure i18n for test environment
if (i18n.isInitialized) {
  i18n.changeLanguage('de')
}

// ============================================
// Mock react-i18next for tests
// ============================================
// Mock entire react-i18next to provide a working context in test environment
// while maintaining real i18n instance
vi.mock('react-i18next', () => {
  return {
    /**
     * Mock I18nextProvider component that simply renders children.
     * @param root0 - The component props.
     * @param root0.children - Children nodes.
     * @returns The rendered children.
     */
    I18nextProvider: ({ children }: { children: React.ReactNode }) => children,
    /**
     * Mock useTranslation hook for testing.
     * @param ns - Optional namespace.
     * @returns Object with translation function, i18n instance, and ready status.
     */
    useTranslation: (ns?: string) => ({
      /**
       * Mock translation function.
       * @param key - Translation key.
       * @param options - Translation options.
       * @returns The translated string.
       */
      t: (key: string, options?: Record<string, unknown>) => {
        // Get translation from real i18n instance
        return i18n.t(key, { ...(ns ? { ns } : {}), ...options })
      },
      i18n,
      ready: true,
    }),
    initReactI18next: {
      type: '3rdParty',
      init: vi.fn(),
    },
  }
})

// Mock ResizeObserver for jsdom
/**
 * Mock implementation of ResizeObserver for testing environment
 */
class ResizeObserverMock {
  observe = vi.fn()
  unobserve = vi.fn()
  disconnect = vi.fn()
}

global.ResizeObserver = ResizeObserverMock

// Mock window.matchMedia for Ant Design
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  /**
   * Mock implementation of window.matchMedia
   * @param query - Media query string to test
   * @returns Object simulating MediaQueryList interface
   */
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    /**
     * Deprecated method to add a listener to media query changes
     */
    addListener: () => {}, // deprecated
    /**
     * Deprecated method to remove a listener from media query changes
     */
    removeListener: () => {}, // deprecated
    /**
     * Adds an event listener for media query changes
     */
    addEventListener: () => {},
    /**
     * Removes an event listener for media query changes
     */
    removeEventListener: () => {},
    /**
     * Dispatches an event to media query listeners
     * @returns Boolean indicating success
     */
    dispatchEvent: () => true,
  }),
})

// Mock localStorage for tests
const localStorageMock = (() => {
  let store: Record<string, string> = {}

  return {
    /**
     * Retrieves a value from the mock localStorage
     * @param key - The key to retrieve
     * @returns The stored value or null if not found
     */
    getItem: (key: string) => store[key] || null,
    /**
     * Sets a value in the mock localStorage
     * @param key - The key to store under
     * @param value - The value to store
     */
    setItem: (key: string, value: string) => {
      store[key] = value.toString()
    },
    /**
     * Removes a value from the mock localStorage
     * @param key - The key to remove
     */
    removeItem: (key: string) => {
      delete store[key]
    },
    /**
     * Clears all values from the mock localStorage
     */
    clear: () => {
      store = {}
    },
    get length() {
      return Object.keys(store).length
    },
    /**
     * Retrieves the key at the specified index from the mock localStorage
     * @param index - The index of the key to retrieve
     * @returns The key at the specified index or null if not found
     */
    key: (index: number) => {
      const keys = Object.keys(store)
      return keys[index] || null
    },
  }
})()

Object.defineProperty(global, 'localStorage', {
  value: localStorageMock,
  writable: true,
})

// Cleanup nach jedem Test
afterEach(() => {
  cleanup()
  resetSession()
  localStorageMock.clear()
  // Lists and tabs keep their state in the query string (#181); jsdom keeps it between tests.
  window.history.replaceState({}, '', '/')
  server.resetHandlers()
})
