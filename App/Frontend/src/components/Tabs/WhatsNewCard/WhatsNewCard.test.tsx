import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { WhatsNewCard } from './WhatsNewCard'
import type { ChangelogEntry } from '@shared/changelog'

const entries: ChangelogEntry[] = [
  {
    date: '2026-01-05',
    type: 'feature',
    title: { de: 'Neues Feature', en: 'New feature' },
    description: { de: 'Beschreibung', en: 'Description' },
  },
  {
    date: '2026-01-01',
    type: 'fix',
    title: { de: 'Ein Fehler wurde behoben', en: 'A bug was fixed' },
    description: { de: 'Fehlerbeschreibung', en: 'Bug description' },
  },
]

describe('WhatsNewCard', () => {
  it('renders the German title/description for each entry with type badges', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <WhatsNewCard entries={entries} />
      </I18nextProvider>
    )

    expect(screen.getByText("Was gibt's Neues")).toBeInTheDocument()
    expect(screen.getByText('Neues Feature')).toBeInTheDocument()
    expect(screen.getByText('Beschreibung')).toBeInTheDocument()
    expect(screen.getByText('Neu')).toBeInTheDocument()
    expect(screen.getByText('Ein Fehler wurde behoben')).toBeInTheDocument()
    expect(screen.getByText('Behoben')).toBeInTheDocument()
  })

  it('shows an empty state when there are no entries', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <WhatsNewCard entries={[]} />
      </I18nextProvider>
    )

    expect(screen.getByText('Noch keine Daten')).toBeInTheDocument()
  })

  it('limits display to the 5 newest entries, sorted by date descending regardless of input order', () => {
    // Deliberately shuffled (not date-ordered) to exercise the component's own sort.
    const shuffledIndices = [3, 0, 6, 2, 5, 1, 4]
    const many: ChangelogEntry[] = shuffledIndices.map((i) => ({
      date: `2026-01-${String(i + 1).padStart(2, '0')}`,
      type: 'feature',
      title: { de: `Feature ${i}`, en: `Feature ${i}` },
      description: { de: 'x', en: 'x' },
    }))

    render(
      <I18nextProvider i18n={i18n}>
        <WhatsNewCard entries={many} />
      </I18nextProvider>
    )

    // Newest 5 by date are indices 6,5,4,3,2 (2026-01-07 down to 2026-01-03).
    expect(screen.getByText('Feature 6')).toBeInTheDocument()
    expect(screen.getByText('Feature 2')).toBeInTheDocument()
    expect(screen.queryByText('Feature 1')).not.toBeInTheDocument()
    expect(screen.queryByText('Feature 0')).not.toBeInTheDocument()
  })

  it('displays the entry date without a timezone-induced day shift', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <WhatsNewCard entries={[entries[0]]} />
      </I18nextProvider>
    )

    // entries[0].date is '2026-01-05'; a UTC-midnight parse formatted in a
    // timezone behind UTC would render as 1/4/2026 instead.
    expect(screen.getByText('5.1.2026')).toBeInTheDocument()
  })

  it('offers the full changelog only when there are more than 5 entries', async () => {
    const many: ChangelogEntry[] = Array.from({ length: 7 }, (_, i) => ({
      date: `2026-01-${String(i + 1).padStart(2, '0')}`,
      type: 'feature',
      title: { de: `Feature ${i}`, en: `Feature ${i}` },
      description: { de: 'x', en: 'x' },
    }))
    const { unmount } = render(
      <I18nextProvider i18n={i18n}>
        <WhatsNewCard entries={entries} />
      </I18nextProvider>
    )
    expect(screen.queryByText('Alle anzeigen')).not.toBeInTheDocument()
    unmount()

    render(
      <I18nextProvider i18n={i18n}>
        <WhatsNewCard entries={many} />
      </I18nextProvider>
    )
    expect(screen.queryByText('Feature 0')).not.toBeInTheDocument()
    await userEvent.click(screen.getByText('Alle anzeigen'))
    expect(screen.getByText('Alle Neuerungen')).toBeInTheDocument()
    expect(screen.getByText('Feature 0')).toBeInTheDocument()
  })
})
