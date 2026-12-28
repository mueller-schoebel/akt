import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Button } from 'antd'
import { KeyOutlined } from '@ant-design/icons'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { EntityListActions } from './EntityListActions'

const record = { id: 1 }

/**
 * Renders the actions cell with sensible defaults.
 * @param props - Prop overrides.
 * @returns Render result.
 */
function renderActions(
  props: Partial<React.ComponentProps<typeof EntityListActions<typeof record>>> = {}
) {
  return render(
    <I18nextProvider i18n={i18n}>
      <EntityListActions
        record={record}
        entityNameSingular="Eintrag"
        handleEdit={vi.fn()}
        handleDelete={vi.fn()}
        t={(key, options) => i18n.t(key, { ns: 'shared', ...options })}
        {...props}
      />
    </I18nextProvider>
  )
}

describe('EntityListActions help tooltips (AT-296)', () => {
  it('gives the built-in edit and delete icons accessible names', () => {
    renderActions()
    expect(screen.getByRole('button', { name: 'Bearbeiten' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Löschen' })).toBeInTheDocument()
  })

  it('shows a tooltip on hover of the edit icon and still edits on click', async () => {
    const handleEdit = vi.fn()
    renderActions({ handleEdit })
    const edit = screen.getByRole('button', { name: 'Bearbeiten' })
    await userEvent.hover(edit)
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Bearbeiten')
    fireEvent.click(edit)
    expect(handleEdit).toHaveBeenCalledWith(record)
  })

  it('keeps delete behind its confirmation popover', async () => {
    const handleDelete = vi.fn()
    renderActions({ handleDelete })
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }))
    expect(handleDelete).not.toHaveBeenCalled()
    fireEvent.click(await screen.findByRole('button', { name: 'Ja' }))
    expect(handleDelete).toHaveBeenCalledWith(1)
  })

  it('adds tooltips to labelled icon-only additionalActions', async () => {
    renderActions({
      additionalActions: () => (
        <Button type="text" icon={<KeyOutlined />} aria-label="Passwort setzen" />
      ),
    })
    await userEvent.hover(screen.getByRole('button', { name: 'Passwort setzen' }))
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Passwort setzen')
  })
})
