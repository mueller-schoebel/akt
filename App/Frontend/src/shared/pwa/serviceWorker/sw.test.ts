import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const OWN_ORIGIN = 'https://admin.example.test'

type MessageListener = (event: { data: unknown; origin: string }) => void

describe('service worker message handler', () => {
  const skipWaiting = vi.fn(() => Promise.resolve())
  const listeners = new Map<string, MessageListener>()

  beforeEach(async () => {
    vi.resetModules()
    skipWaiting.mockClear()
    listeners.clear()
    vi.stubGlobal('self', {
      __PRECACHE_MANIFEST__: [],
      __SW_VERSION__: 'test',
      location: { origin: OWN_ORIGIN },
      skipWaiting,
      addEventListener: (type: string, listener: MessageListener) => listeners.set(type, listener),
    })
    await import('./sw')
  })

  afterEach(() => vi.unstubAllGlobals())

  const send = (data: unknown, origin: string) => listeners.get('message')?.({ data, origin })

  it('activates the waiting worker when its own page asks for it', () => {
    send({ type: 'SKIP_WAITING' }, OWN_ORIGIN)
    expect(skipWaiting).toHaveBeenCalledOnce()
  })

  it.each(['https://other.example.test', ''])('ignores messages from origin "%s"', (origin) => {
    send({ type: 'SKIP_WAITING' }, origin)
    expect(skipWaiting).not.toHaveBeenCalled()
  })

  it.each([null, 'SKIP_WAITING', { type: 'OTHER' }])('ignores the unknown message %j', (data) => {
    send(data, OWN_ORIGIN)
    expect(skipWaiting).not.toHaveBeenCalled()
  })
})
