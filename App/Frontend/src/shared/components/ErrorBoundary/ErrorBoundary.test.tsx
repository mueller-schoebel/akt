/**
 * ErrorBoundary Component Tests
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ErrorBoundary } from './ErrorBoundary'

function Bomb(): never {
  throw new Error('Boom')
}

describe('ErrorBoundary', () => {
  let consoleErrorSpy: ReturnType<typeof vi.spyOn>

  beforeEach(() => {
    // React logs the caught error to console.error; silence it for this test.
    consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    consoleErrorSpy.mockRestore()
  })

  it('renders children when there is no error', () => {
    render(
      <ErrorBoundary>
        <div>Safe content</div>
      </ErrorBoundary>
    )

    expect(screen.getByText('Safe content')).toBeInTheDocument()
  })

  it('renders the translated fallback UI when a child throws', async () => {
    render(
      <ErrorBoundary>
        <Bomb />
      </ErrorBoundary>
    )

    expect(await screen.findByText('Etwas ist schiefgelaufen')).toBeInTheDocument()
    expect(
      screen.getByText('Es ist ein unerwarteter Fehler aufgetreten. Bitte laden Sie die Seite neu.')
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Seite neu laden/ })).toBeInTheDocument()
  })

  it('does not leak the crashed subtree into the fallback UI', () => {
    render(
      <ErrorBoundary>
        <Bomb />
      </ErrorBoundary>
    )

    expect(screen.queryByText('Safe content')).not.toBeInTheDocument()
  })

  it('still offers the reload when the fallback page cannot be loaded', async () => {
    vi.resetModules()
    vi.doMock('./components/ErrorResult', () => {
      throw new Error('Failed to fetch dynamically imported module')
    })
    const { ErrorBoundary: Boundary } = await import('./ErrorBoundary')

    render(
      <Boundary>
        <Bomb />
      </Boundary>
    )

    expect(await screen.findByRole('alert')).toHaveTextContent('Etwas ist schiefgelaufen')
    expect(screen.getByRole('button', { name: /Seite neu laden/ })).toBeInTheDocument()
    vi.doUnmock('./components/ErrorResult')
  })
})
