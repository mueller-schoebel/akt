import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import type { ChangelogEntry } from '@shared/changelog'
import { ChangelogModal } from './ChangelogModal'

const entries: ChangelogEntry[] = [
  {
    date: '2026-01-01',
    type: 'fix',
    title: { de: 'Alter Fehler', en: 'Old bug' },
    description: { de: 'Sortierung repariert', en: 'Sorting repaired' },
  },
  {
    date: '2026-03-01',
    type: 'feature',
    title: { de: 'Neues Ding', en: 'New thing' },
    description: { de: 'Etwas Neues', en: 'Something new' },
  },
]

function renderModal() {
  return render(
    <I18nextProvider i18n={i18n}>
      <ChangelogModal entries={entries} open onClose={vi.fn()} />
    </I18nextProvider>
  )
}

/**
 * Titles in DOM order, to assert the sort order.
 * @returns The visible entry titles, top to bottom.
 */
function titlesInOrder() {
  return screen
    .getAllByText(/Alter Fehler|Neues Ding/)
    .map((node) => node.textContent)
}

describe('ChangelogModal', () => {
  it('lists every entry newest first by default', () => {
    renderModal()
    expect(titlesInOrder()).toEqual(['Neues Ding', 'Alter Fehler'])
  })

  it('reverses the order when sorting oldest first', async () => {
    renderModal()
    await userEvent.click(screen.getByRole('combobox'))
    await userEvent.click(screen.getByText('Älteste zuerst'))
    expect(titlesInOrder()).toEqual(['Alter Fehler', 'Neues Ding'])
  })

  it('filters by entry type', async () => {
    renderModal()
    await userEvent.click(screen.getByText('Behoben', { selector: '.ant-segmented-item-label' }))
    expect(screen.getByText('Alter Fehler')).toBeInTheDocument()
    expect(screen.queryByText('Neues Ding')).not.toBeInTheDocument()
  })

  it('filters by search text across title and description and shows an empty state', async () => {
    renderModal()
    const search = screen.getByPlaceholderText('Neuerungen durchsuchen')
    await userEvent.type(search, 'sortierung')
    expect(screen.getByText('Alter Fehler')).toBeInTheDocument()
    expect(screen.queryByText('Neues Ding')).not.toBeInTheDocument()

    await userEvent.clear(search)
    await userEvent.type(search, 'zzz')
    expect(screen.getByText('Keine passenden Neuerungen')).toBeInTheDocument()
  })
})
