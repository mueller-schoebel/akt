/**
 * YearContext Provider Tests
 *
 * AT-142: the "current year" is now pure client/session state (URL param
 * + localStorage), with no backend persistence — these tests replace the
 * previous API-backed behavior's coverage.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, act } from '@testing-library/react'
import { useContext } from 'react'
import { YearProvider } from './YearContext'
import { YearContext } from './yearContext'
import type { YearContextType } from './yearContext'

let capturedContext: YearContextType | null = null

function TestConsumer() {
  const context = useContext(YearContext)
  if (context) {
    capturedContext = context
  }
  if (!context) return <div>No Context</div>
  return <span data-testid="current-year">{context.currentYear}</span>
}

describe('YearContext', () => {
  beforeEach(() => {
    localStorage.clear()
    window.history.replaceState({}, '', '/')
    capturedContext = null
  })

  it('defaults to the current calendar year when nothing is stored', () => {
    render(
      <YearProvider>
        <TestConsumer />
      </YearProvider>
    )

    expect(screen.getByTestId('current-year').textContent).toBe(
      String(new Date().getFullYear())
    )
  })

  it('reads the year from the aktuelles_jahr URL param on mount', () => {
    window.history.replaceState({}, '', '/?aktuelles_jahr=2027')

    render(
      <YearProvider>
        <TestConsumer />
      </YearProvider>
    )

    expect(screen.getByTestId('current-year').textContent).toBe('2027')
  })

  it('keeps the aktuelles_jahr param in the URL so the view can be shared', () => {
    window.history.replaceState({}, '', '/?aktuelles_jahr=2027&foo=bar')

    render(
      <YearProvider>
        <TestConsumer />
      </YearProvider>
    )

    const params = new URLSearchParams(window.location.search)
    expect(params.get('aktuelles_jahr')).toBe('2027')
    expect(params.get('foo')).toBe('bar')
  })

  it('falls back to localStorage when no URL param is present', () => {
    localStorage.setItem('tombola_current_year', '2022')

    render(
      <YearProvider>
        <TestConsumer />
      </YearProvider>
    )

    expect(screen.getByTestId('current-year').textContent).toBe('2022')
  })

  it('setYear updates state and persists to localStorage', async () => {
    render(
      <YearProvider>
        <TestConsumer />
      </YearProvider>
    )

    await act(async () => {
      await capturedContext?.setYear(2030)
    })

    expect(screen.getByTestId('current-year').textContent).toBe('2030')
    expect(localStorage.getItem('tombola_current_year')).toBe('2030')
  })

  it('setYear rejects years outside the valid range', async () => {
    render(
      <YearProvider>
        <TestConsumer />
      </YearProvider>
    )

    await expect(capturedContext?.setYear(1999)).rejects.toThrow(
      'Jahr muss zwischen 2020 und 2100 liegen'
    )
  })
})
