import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, act } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { DemoBanner } from './DemoBanner'

describe('DemoBanner', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-07-26T10:00:00Z'))
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('renders the shared-sandbox notice', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <DemoBanner expiresAt="2026-07-26T13:24:00Z" />
      </I18nextProvider>
    )

    expect(
      screen.getByText(/gemeinsam genutzte Demo-Umgebung|shared demo sandbox/i)
    ).toBeInTheDocument()
  })

  it('shows an hours+minutes countdown when more than an hour remains', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <DemoBanner expiresAt="2026-07-26T13:24:00Z" />
      </I18nextProvider>
    )

    expect(screen.getByText(/3h 24min/)).toBeInTheDocument()
  })

  it('shows a minutes-only countdown when under an hour remains', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <DemoBanner expiresAt="2026-07-26T10:42:00Z" />
      </I18nextProvider>
    )

    expect(screen.getByText(/42min/)).toBeInTheDocument()
  })

  it('shows the expired state once the deadline has passed', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <DemoBanner expiresAt="2026-07-26T09:00:00Z" />
      </I18nextProvider>
    )

    expect(
      screen.getByText(/abgelaufen|expired/i)
    ).toBeInTheDocument()
  })

  it('recomputes the countdown on the refresh interval', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <DemoBanner expiresAt="2026-07-26T10:42:00Z" />
      </I18nextProvider>
    )

    expect(screen.getByText(/42min/)).toBeInTheDocument()

    vi.setSystemTime(new Date('2026-07-26T10:01:00Z'))
    act(() => {
      vi.advanceTimersByTime(30_000)
    })

    expect(screen.getByText(/41min/)).toBeInTheDocument()
  })
})
