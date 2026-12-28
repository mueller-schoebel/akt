import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { EnvironmentBanner } from './EnvironmentBanner'

const renderBanner = (productionUrl?: string) =>
  render(
    <I18nextProvider i18n={i18n}>
      <EnvironmentBanner productionUrl={productionUrl} />
    </I18nextProvider>
  )

describe('EnvironmentBanner', () => {
  it('renders nothing when no production URL is configured', () => {
    const { container } = renderBanner('')

    expect(container).toBeEmptyDOMElement()
  })

  it('shows the notice and a link to the production system', () => {
    renderBanner('https://akt.example.com')

    expect(screen.getByText(/Testumgebung|Test environment/i)).toBeInTheDocument()
    const link = screen.getByRole('link', { name: 'https://akt.example.com' })
    expect(link).toHaveAttribute('href', 'https://akt.example.com/')
  })

  it('announces itself politely to assistive technology', () => {
    renderBanner('https://akt.example.com')

    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it.each(['javascript:alert(1)', 'data:text/html,<b>x</b>', 'ftp://example.test', 'not a url'])(
    'renders nothing for the unsafe or invalid value %s',
    (value) => {
      const { container } = renderBanner(value)

      expect(container).toBeEmptyDOMElement()
    }
  )
})
