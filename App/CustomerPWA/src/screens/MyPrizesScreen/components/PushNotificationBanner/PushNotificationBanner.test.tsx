/**
 * PushNotificationBanner tests.
 */

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../../../i18n/i18n'
import { PushNotificationBanner } from './PushNotificationBanner'

function renderBanner() {
  return render(
    <I18nextProvider i18n={i18n}>
      <PushNotificationBanner accessToken="my-token" />
    </I18nextProvider>
  )
}

describe('PushNotificationBanner', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the opt-in prompt when the browser supports push and permission is undecided', () => {
    vi.stubGlobal('Notification', { permission: 'default', requestPermission: vi.fn() })
    vi.stubGlobal('PushManager', function PushManager() {})
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: { ready: Promise.resolve({ pushManager: {} }) },
    })

    renderBanner()

    expect(
      screen.getByText('Verpasse keine Türöffnung mehr — Benachrichtigungen aktivieren?')
    ).toBeInTheDocument()
  })

  it('renders nothing when the browser does not support the Push API', () => {
    vi.stubGlobal('Notification', undefined)

    const { container } = renderBanner()

    expect(container).toBeEmptyDOMElement()
  })

  it('renders nothing when permission was already denied', () => {
    vi.stubGlobal('Notification', { permission: 'denied', requestPermission: vi.fn() })
    vi.stubGlobal('PushManager', function PushManager() {})
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: { ready: Promise.resolve({ pushManager: {} }) },
    })

    const { container } = renderBanner()

    expect(container).toBeEmptyDOMElement()
  })
})
