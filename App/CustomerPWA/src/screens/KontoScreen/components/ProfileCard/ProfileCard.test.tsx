/**
 * ProfileCard Component Tests
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../../../i18n/i18n'
import { ProfileCard } from './ProfileCard'

function renderCard(props: Partial<React.ComponentProps<typeof ProfileCard>> = {}) {
  const onLogout = vi.fn()
  render(
    <I18nextProvider i18n={i18n}>
      <ProfileCard onLogout={onLogout} {...props} />
    </I18nextProvider>
  )
  return { onLogout }
}

describe('ProfileCard', () => {
  it('renders fallback title and status badge when no name or email is set', () => {
    renderCard()

    expect(screen.getByText('Dein Kundenkonto')).toBeInTheDocument()
    expect(screen.getByText('Angemeldet')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Abmelden/i })).toBeInTheDocument()
  })

  it('renders full name and initials when provided', () => {
    renderCard({ firstName: 'Ada', lastName: 'Lovelace' })

    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.getByText('AL')).toBeInTheDocument()
  })

  it('renders email under full name when both are provided', () => {
    renderCard({ firstName: 'Ada', lastName: 'Lovelace', email: 'ada@example.com' })

    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.getByText('ada@example.com')).toBeInTheDocument()
  })

  it('calls onLogout when clicking logout button', () => {
    const { onLogout } = renderCard()

    fireEvent.click(screen.getByRole('button', { name: /Abmelden/i }))
    expect(onLogout).toHaveBeenCalledOnce()
  })
})
