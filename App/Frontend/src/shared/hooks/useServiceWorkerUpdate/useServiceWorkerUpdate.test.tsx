import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useServiceWorkerUpdate } from './useServiceWorkerUpdate'

/**
 * Minimal fake of a ServiceWorker.
 * @returns The fake worker.
 */
const fakeWorker = () => {
  const worker = new EventTarget() as EventTarget & {
    state: string
    postMessage: ReturnType<typeof vi.fn>
  }
  worker.state = 'installing'
  worker.postMessage = vi.fn()
  return worker
}

/**
 * Installs a fake navigator.serviceWorker.
 * @param opts - Existing controller / waiting worker.
 * @param opts.controller - Whether a worker already controls the page.
 * @param opts.waiting - A worker already waiting at registration time.
 * @returns The fakes.
 */
const installFake = (opts: { controller: boolean; waiting?: unknown }) => {
  const reg = Object.assign(new EventTarget(), {
    waiting: opts.waiting ?? null,
    installing: null as unknown,
    update: vi.fn().mockResolvedValue(undefined),
    unregister: vi.fn().mockResolvedValue(true),
  })
  const container = Object.assign(new EventTarget(), {
    controller: opts.controller ? {} : null,
    register: vi.fn().mockResolvedValue(reg),
    getRegistrations: vi.fn().mockResolvedValue([reg]),
  })
  Object.defineProperty(navigator, 'serviceWorker', { value: container, configurable: true })
  return { reg, container }
}

afterEach(() => {
  // @ts-expect-error -- remove the fake again
  delete navigator.serviceWorker
})

describe('useServiceWorkerUpdate (AT-287)', () => {
  it('does not register outside production builds (tests/dev)', () => {
    const { container } = installFake({ controller: false })
    renderHook(() => useServiceWorkerUpdate())
    expect(container.register).not.toHaveBeenCalled()
  })

  it('registers /sw.js when enabled and offers no update on first install', async () => {
    const { container } = installFake({ controller: false, waiting: fakeWorker() })
    const { result } = renderHook(() =>
      useServiceWorkerUpdate({ enabled: true, killSwitch: false })
    )
    await waitFor(() => expect(container.register).toHaveBeenCalledWith('/sw.js', { scope: '/' }))
    expect(result.current.updateAvailable).toBe(false)
  })

  it('offers an update once a new worker is installed, and applies it only on demand', async () => {
    const { reg, container } = installFake({ controller: true })
    const { result } = renderHook(() =>
      useServiceWorkerUpdate({ enabled: true, killSwitch: false })
    )
    await waitFor(() => expect(container.register).toHaveBeenCalled())
    await act(async () => {})

    const worker = fakeWorker()
    reg.installing = worker
    act(() => {
      reg.dispatchEvent(new Event('updatefound'))
      worker.state = 'installed'
      worker.dispatchEvent(new Event('statechange'))
    })
    expect(result.current.updateAvailable).toBe(true)
    expect(worker.postMessage).not.toHaveBeenCalled()

    const reload = vi.fn()
    vi.stubGlobal('location', { ...window.location, reload })
    act(() => result.current.applyUpdate())
    expect(worker.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' })
    expect(reload).not.toHaveBeenCalled()
    container.dispatchEvent(new Event('controllerchange'))
    expect(reload).toHaveBeenCalledTimes(1)
    vi.unstubAllGlobals()
  })

  it('kill switch unregisters instead of registering', async () => {
    const { reg, container } = installFake({ controller: true })
    renderHook(() => useServiceWorkerUpdate({ enabled: true, killSwitch: true }))
    await waitFor(() => expect(reg.unregister).toHaveBeenCalled())
    expect(container.register).not.toHaveBeenCalled()
  })
})
