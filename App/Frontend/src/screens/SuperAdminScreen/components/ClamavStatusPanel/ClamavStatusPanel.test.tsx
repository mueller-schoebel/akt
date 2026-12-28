import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react'
import type { ReactNode } from 'react'
import { App } from 'antd'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { systemHealthService } from '@shared/services/systemHealth/systemHealthService'
import { server } from '@/tests/mswServer'
import { ClamavStatusPanel } from './ClamavStatusPanel'

/**
 * Test wrapper providing i18n and antd App context.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

const tr = (key: string) => i18n.t(key, { ns: 'shared' })
// The accessible name of an icon button is "<icon aria-label> <text>", so match the trailing label.
const labelMatcher = (key: string) => new RegExp(`(^|\\s)${tr(key)}$`)
const startName = () => labelMatcher('clamav_status.start')
const restartName = () => labelMatcher('clamav_status.restart')

const status = (state: string, reason: string | null = null) =>
  http.get('*/api/platform/clamav', () => HttpResponse.json({ state, reason }))

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ClamavStatusPanel', () => {
  it('shows a running scanner with restart but without a start button', async () => {
    server.use(status('ok'))
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    expect(await screen.findByText(tr('clamav_status.state.ok'))).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: startName() })).toBeNull()
    expect(screen.getByRole('button', { name: restartName() })).toBeInTheDocument()
  })

  it('shows the diagnosed reason and a start button when down', async () => {
    server.use(status('down', 'container_stopped'))
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    expect(
      await screen.findByText(tr('clamav_status.reason.container_stopped'))
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: startName() })).toBeInTheDocument()
  })

  it('starts the container and shows the starting state', async () => {
    let startCalls = 0
    server.use(
      status('down', 'container_stopped'),
      http.post('*/api/platform/clamav/start', () => {
        startCalls += 1
        return HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
      })
    )
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    fireEvent.click(await screen.findByRole('button', { name: startName() }))
    expect(await screen.findByText(tr('clamav_status.state.starting'))).toBeInTheDocument()
    expect(startCalls).toBe(1)
    expect(screen.queryByRole('button', { name: startName() })).toBeNull()
  })

  it('restarts only after confirming the popconfirm', async () => {
    let restartCalls = 0
    server.use(
      status('ok'),
      http.post('*/api/platform/clamav/restart', () => {
        restartCalls += 1
        return HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
      })
    )
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    fireEvent.click(await screen.findByRole('button', { name: restartName() }))
    expect(await screen.findByText(tr('clamav_status.restart_confirm_title'))).toBeInTheDocument()
    expect(restartCalls).toBe(0)
    const confirm = document.querySelector('.ant-popconfirm-buttons .ant-btn-primary')
    expect(confirm).not.toBeNull()
    fireEvent.click(confirm as Element)
    expect(await screen.findByText(tr('clamav_status.state.starting'))).toBeInTheDocument()
    expect(restartCalls).toBe(1)
  })

  it('shows a translated error when the action fails and keeps the controls', async () => {
    server.use(
      status('down', 'container_stopped'),
      http.post('*/api/platform/clamav/start', () =>
        HttpResponse.json({ error_code: 'platform.clamav_docker_unavailable' }, { status: 500 })
      )
    )
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    fireEvent.click(await screen.findByRole('button', { name: startName() }))
    expect(
      await screen.findByText(tr('errors.platform.clamav_docker_unavailable'))
    ).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: startName() })).toBeEnabled())
  })

  it('shows a message (not the raw backend text) on a 429 rate limit', async () => {
    server.use(
      status('down', 'container_stopped'),
      http.post('*/api/platform/clamav/start', () =>
        HttpResponse.json({ message: 'RAW_BACKEND_TEXT' }, { status: 429 })
      )
    )
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    fireEvent.click(await screen.findByRole('button', { name: startName() }))
    await waitFor(() => {
      expect(document.querySelector('.ant-message-error')).not.toBeNull()
    })
    expect(screen.getByText(tr('clamav_status.action_error'))).toBeInTheDocument()
    expect(screen.queryByText('RAW_BACKEND_TEXT')).toBeNull()
  })

  it('shows a load error when the initial status request fails', async () => {
    server.use(http.get('*/api/platform/clamav', () => HttpResponse.json({}, { status: 500 })))
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    // 5xx resolves to the generic server-error text via translateApiError, not the raw body.
    expect(await screen.findByText(tr('errors.server_error'))).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: startName() })).toBeNull()
  })

  describe('polling', () => {
    /**
     * Sets up a down scanner whose GET responses follow the given sequence
     * after the start action (last entry repeats), and spies on the interval
     * timers so the poll tick can be driven deterministically (no real waits).
     * @param afterStart - Responses (state or 'fail') for GETs after start.
     * @returns Accessors for the poll counter and the captured 3s interval.
     */
    function setupPolling(afterStart: string[]) {
      let started = false
      let polls = 0
      server.use(
        http.get('*/api/platform/clamav', () => {
          if (!started) return HttpResponse.json({ state: 'down', reason: 'container_stopped' })
          const next = afterStart[Math.min(polls, afterStart.length - 1)]
          polls += 1
          if (next === 'fail') return HttpResponse.json({}, { status: 500 })
          return HttpResponse.json({ state: next, reason: null })
        }),
        http.post('*/api/platform/clamav/start', () => {
          started = true
          return HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
        })
      )
      const setSpy = vi.spyOn(globalThis, 'setInterval')
      const clearSpy = vi.spyOn(globalThis, 'clearInterval')
      const pollIndexes = () =>
        setSpy.mock.calls.map((c, i) => (c[1] === 3000 ? i : -1)).filter((i) => i >= 0)
      return {
        polls: () => polls,
        intervalCount: () => pollIndexes().length,
        // The interval is created in a passive effect, which React may flush
        // in a later task than the commit that renders "starting" — so
        // findByText can resolve before setInterval ran (flaky under load,
        // #1021). Wait for the interval itself before driving or checking it.
        intervalStarted: () => waitFor(() => expect(pollIndexes()).toHaveLength(1)),
        // Fires the captured poll callback once, like the 3s timer would, and
        // waits until that poll's request and state updates have settled.
        tick: async () => {
          const cb = setSpy.mock.calls[pollIndexes()[0]][0] as () => Promise<void>
          await act(async () => {
            await cb()
          })
        },
        // Whether the captured poll interval has been cleared.
        cleared: () =>
          clearSpy.mock.calls.some((c) => c[0] === setSpy.mock.results[pollIndexes()[0]].value),
      }
    }

    it('polls until ok, then clears the interval', async () => {
      const p = setupPolling(['starting', 'ok'])
      render(<ClamavStatusPanel />, { wrapper: TestWrapper })
      fireEvent.click(await screen.findByRole('button', { name: startName() }))
      await screen.findByText(tr('clamav_status.state.starting'))
      await p.intervalStarted()
      expect(p.polls()).toBe(0)
      expect(p.cleared()).toBe(false)

      await p.tick()
      expect(p.polls()).toBe(1)
      expect(screen.getByText(tr('clamav_status.state.starting'))).toBeInTheDocument()
      expect(p.cleared()).toBe(false)

      await p.tick()
      expect(await screen.findByText(tr('clamav_status.state.ok'))).toBeInTheDocument()
      expect(p.polls()).toBe(2)
      await waitFor(() => expect(p.cleared()).toBe(true))
      expect(p.intervalCount()).toBe(1)
    })

    it('does not start a new poll while the previous poll request is still pending', async () => {
      let started = false
      let gets = 0
      let releaseFirstPoll: () => void = () => {}
      server.use(
        http.get('*/api/platform/clamav', async () => {
          if (!started) return HttpResponse.json({ state: 'down', reason: 'container_stopped' })
          gets += 1
          // Only the first poll after the start action is held open (a slow request).
          if (gets === 1) {
            await new Promise<void>((resolve) => {
              releaseFirstPoll = resolve
            })
          }
          return HttpResponse.json({ state: 'starting', reason: null })
        }),
        http.post('*/api/platform/clamav/start', () => {
          started = true
          return HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
        })
      )
      const getSpy = vi.spyOn(systemHealthService, 'getClamavStatus')
      const setSpy = vi.spyOn(globalThis, 'setInterval')
      const pollTick = () =>
        setSpy.mock.calls.find((c) => c[1] === 3000)?.[0] as (() => Promise<void>) | undefined
      render(<ClamavStatusPanel />, { wrapper: TestWrapper })
      fireEvent.click(await screen.findByRole('button', { name: startName() }))
      await screen.findByText(tr('clamav_status.state.starting'))
      await waitFor(() => expect(pollTick()).toBeDefined())
      const poll = pollTick() as () => Promise<void>
      const baseline = getSpy.mock.calls.length

      const pending = poll()
      expect(getSpy.mock.calls.length).toBe(baseline + 1)
      // The held handler runs asynchronously; wait until it has set releaseFirstPoll.
      await waitFor(() => expect(gets).toBe(1))
      // Interval ticks while the first poll is still pending must be skipped.
      void poll()
      void poll()
      expect(getSpy.mock.calls.length).toBe(baseline + 1)

      releaseFirstPoll()
      await act(async () => {
        await pending
      })
      // Once the pending poll has completed, the next tick polls again.
      await act(async () => {
        await poll()
      })
      expect(getSpy.mock.calls.length).toBe(baseline + 2)
    })

    it('discards a poll issued before a newer action response (stale poll)', async () => {
      const realSetInterval = globalThis.setInterval
      let pollTick: (() => Promise<void>) | undefined
      // Capture the 3 s poll callback instead of arming a real timer, so no
      // unscripted tick can add a GET while the scripted requests are in flight.
      vi.spyOn(globalThis, 'setInterval').mockImplementation(
        (...args: Parameters<typeof setInterval>) => {
          if (args[1] !== 3000) return realSetInterval(...args)
          pollTick = args[0] as () => Promise<void>
          return 0 as unknown as ReturnType<typeof setInterval>
        }
      )
      let gets = 0
      let releaseStalePoll: () => void = () => {}
      server.use(
        http.get('*/api/platform/clamav', async () => {
          gets += 1
          // 1: initial load, 2: first poll (down, so the start button is back),
          // 3: a poll held open until the second start action has been applied.
          if (gets <= 2) return HttpResponse.json({ state: 'down', reason: 'container_stopped' })
          if (gets === 3) {
            await new Promise<void>((resolve) => {
              releaseStalePoll = resolve
            })
            return HttpResponse.json({ state: 'down', reason: 'container_stopped' })
          }
          return HttpResponse.json({ state: 'starting', reason: null })
        }),
        http.post('*/api/platform/clamav/start', () =>
          HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
        )
      )
      render(<ClamavStatusPanel />, { wrapper: TestWrapper })
      fireEvent.click(await screen.findByRole('button', { name: startName() }))
      await screen.findByText(tr('clamav_status.state.starting'))
      await waitFor(() => expect(pollTick).toBeDefined())
      const poll = pollTick as () => Promise<void>

      // Poll #1 reports "down" again, so the start button is back.
      await act(async () => {
        await poll()
      })
      expect(await screen.findByRole('button', { name: startName() })).toBeInTheDocument()

      // Poll #2 is issued now and stays pending with its (stale) "down" response.
      const stalePoll = poll()
      await waitFor(() => expect(gets).toBe(3))

      // The newer start action answers "starting" while the stale poll is still open.
      fireEvent.click(screen.getByRole('button', { name: startName() }))
      await screen.findByText(tr('clamav_status.state.starting'))

      releaseStalePoll()
      await act(async () => {
        await stalePoll
      })
      expect(screen.getByText(tr('clamav_status.state.starting'))).toBeInTheDocument()
      expect(screen.queryByText(tr('clamav_status.state.down'))).toBeNull()
      expect(screen.queryByText(tr('clamav_status.reason.container_stopped'))).toBeNull()
    })

    it('clears the interval on unmount', async () => {
      const p = setupPolling(['starting'])
      const { unmount } = render(<ClamavStatusPanel />, { wrapper: TestWrapper })
      fireEvent.click(await screen.findByRole('button', { name: startName() }))
      await screen.findByText(tr('clamav_status.state.starting'))
      await p.intervalStarted()
      expect(p.cleared()).toBe(false)

      unmount()
      expect(p.cleared()).toBe(true)
    })

    it('keeps the loaded status when a poll request fails and recovers afterwards', async () => {
      const p = setupPolling(['fail', 'ok'])
      render(<ClamavStatusPanel />, { wrapper: TestWrapper })
      fireEvent.click(await screen.findByRole('button', { name: startName() }))
      await screen.findByText(tr('clamav_status.state.starting'))
      await p.intervalStarted()

      // tick() awaits the failed poll, so the error state update has landed here.
      await p.tick()
      expect(p.polls()).toBe(1)
      expect(document.querySelector('.ant-alert')).toBeNull()
      expect(screen.getByText(tr('clamav_status.state.starting'))).toBeInTheDocument()
      expect(p.cleared()).toBe(false)

      await p.tick()
      expect(await screen.findByText(tr('clamav_status.state.ok'))).toBeInTheDocument()
    })
  })
})
