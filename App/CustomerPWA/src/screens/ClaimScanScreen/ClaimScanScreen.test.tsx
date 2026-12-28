/**
 * ClaimScanScreen tests (HAP-48).
 */

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route, useLocation } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../i18n/i18n'
import { ClaimScanScreen } from './ClaimScanScreen'
import { setAuthSession } from '../../utils/authSession'

const SECRET = 'e2e00000-0000-0000-0000-000000000001'

/**
 * Renders the current location so tests can assert where the screen navigated to.
 * @returns The location text.
 */
function LocationProbe() {
  const location = useLocation()
  return <p data-testid="location">{`${location.pathname}${location.search}`}</p>
}

/**
 * Renders the scan screen at `/kunde/test-org/claim` with a catch-all probe route.
 * @returns The render result.
 */
function renderScreen() {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={['/kunde/test-org/claim']}>
        <Routes>
          <Route path="/kunde/:orgSlug/claim" element={<ClaimScanScreen />} />
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('ClaimScanScreen', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('prompts to log in, returning to the scanner afterwards, when not authenticated', () => {
    renderScreen()

    expect(
      screen.getByText('Bitte melde dich an oder erstelle ein Konto, um deine Gewinnnummer zu registrieren.')
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Bereits ein Konto/i })).toHaveAttribute(
      'href',
      '/kunde/test-org/login?redirect=%2Fkunde%2Ftest-org%2Fclaim'
    )
    expect(screen.queryByRole('button', { name: 'QR-Code scannen' })).not.toBeInTheDocument()
  })

  it('continues to the auto-claim deep link when a pasted export URL is entered by hand', () => {
    setAuthSession('my-token')
    renderScreen()

    fireEvent.change(screen.getByLabelText('Dein Code'), {
      target: { value: `https://tombola.example.org/kunde/test-org/claim/${SECRET}?number=501` },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))

    expect(screen.getByTestId('location')).toHaveTextContent(`/kunde/test-org/claim/${SECRET}?number=501`)
  })

  it('combines a bare typed code with the typed winning number', () => {
    setAuthSession('my-token')
    renderScreen()

    fireEvent.change(screen.getByLabelText('Dein Code'), { target: { value: SECRET } })
    fireEvent.change(screen.getByLabelText('Deine Gewinnnummer'), { target: { value: '42' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))

    expect(screen.getByTestId('location')).toHaveTextContent(`/kunde/test-org/claim/${SECRET}?number=42`)
  })

  it('shows a translated error for a code that is not a ticket code', () => {
    setAuthSession('my-token')
    renderScreen()

    fireEvent.change(screen.getByLabelText('Dein Code'), { target: { value: 'https://evil.example.com/' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))

    expect(screen.getByRole('alert')).toHaveTextContent('Das ist kein gültiger Code von einem Adventskalender-Los.')
    expect(screen.queryByTestId('location')).not.toBeInTheDocument()
  })

  it('navigates straight to the claim once the camera reads a ticket QR code', async () => {
    setAuthSession('my-token')
    const stopTrack = vi.fn()
    Object.defineProperty(navigator, 'mediaDevices', {
      value: { getUserMedia: vi.fn(async () => ({ getTracks: () => [{ stop: stopTrack }] })) },
      configurable: true,
    })
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
    vi.stubGlobal(
      'BarcodeDetector',
      class {
        detect = async () => [{ rawValue: `http://localhost:5174/kunde/other-org/claim/${SECRET}?number=7` }]
      }
    )
    renderScreen()

    fireEvent.click(screen.getByRole('button', { name: 'QR-Code scannen' }))

    // The QR code's own org wins over the org the scanner was opened from.
    await waitFor(() =>
      expect(screen.getByTestId('location')).toHaveTextContent(`/kunde/other-org/claim/${SECRET}?number=7`)
    )
    expect(stopTrack).toHaveBeenCalled()
  })

  it('offers manual entry when the camera is unavailable', async () => {
    setAuthSession('my-token')
    Object.defineProperty(navigator, 'mediaDevices', { value: undefined, configurable: true })
    renderScreen()

    fireEvent.click(screen.getByRole('button', { name: 'QR-Code scannen' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Die Kamera ist hier nicht verfügbar')
    expect(screen.getByLabelText('Dein Code')).toBeInTheDocument()
  })
})
