import type { ReactElement } from 'react'
import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App as AntApp } from 'antd'
import { EntityCardList } from './EntityCardList'
import type { EntityCardRenderResult } from './EntityCardList'

interface TestEntity {
  id: number
  name: string
}

const entities: TestEntity[] = [
  { id: 1, name: 'Alice' },
  { id: 2, name: 'Bob' },
]

function renderCard(record: TestEntity): EntityCardRenderResult {
  return {
    compact: <span>{record.name}</span>,
    expanded: <span>Details for {record.name}</span>,
  }
}

function renderWithApp(ui: ReactElement) {
  return render(<AntApp>{ui}</AntApp>)
}

describe('EntityCardList', () => {
  it('renders the compact content for every entity, collapsed by default', () => {
    renderWithApp(
      <EntityCardList
        entities={entities}
        renderMobileCard={renderCard}
        entityNameSingular="item"
        handleEdit={vi.fn()}
        handleDelete={vi.fn()}
        t={(key) => key}
      />
    )
    expect(screen.getByText('Alice')).toBeInTheDocument()
    expect(screen.getByText('Bob')).toBeInTheDocument()
    expect(screen.queryByText('Details for Alice')).not.toBeInTheDocument()
  })

  it('expands a card on click to show its detail content and actions', async () => {
    renderWithApp(
      <EntityCardList
        entities={entities}
        renderMobileCard={renderCard}
        entityNameSingular="item"
        handleEdit={vi.fn()}
        handleDelete={vi.fn()}
        t={(key) => key}
      />
    )
    await userEvent.click(screen.getByText('Alice'))
    expect(screen.getByText('Details for Alice')).toBeInTheDocument()
    expect(screen.queryByText('Details for Bob')).not.toBeInTheDocument()
  })

  it('collapses back on a second click', async () => {
    renderWithApp(
      <EntityCardList
        entities={entities}
        renderMobileCard={renderCard}
        entityNameSingular="item"
        handleEdit={vi.fn()}
        handleDelete={vi.fn()}
        t={(key) => key}
      />
    )
    await userEvent.click(screen.getByText('Alice'))
    expect(screen.getByText('Details for Alice')).toBeInTheDocument()
    await userEvent.click(screen.getByText('Alice'))
    expect(screen.queryByText('Details for Alice')).not.toBeInTheDocument()
  })

  it('calls handleEdit when the expanded card\'s edit action is clicked', async () => {
    const handleEdit = vi.fn()
    renderWithApp(
      <EntityCardList
        entities={entities}
        renderMobileCard={renderCard}
        entityNameSingular="item"
        handleEdit={handleEdit}
        handleDelete={vi.fn()}
        t={(key) => key}
      />
    )
    await userEvent.click(screen.getByText('Alice'))
    // EntityListActions renders an icon-only edit Button (named by its help text) in the expanded body —
    // click it and confirm the right record was passed through.
    await userEvent.click(screen.getByRole('button', { name: 'Bearbeiten' }))
    expect(handleEdit).toHaveBeenCalledWith(entities[0])
  })

  it('toggles a card from the keyboard and exposes aria-expanded', async () => {
    renderWithApp(
      <EntityCardList
        entities={entities}
        renderMobileCard={renderCard}
        entityNameSingular="item"
        handleEdit={vi.fn()}
        handleDelete={vi.fn()}
        t={(key) => key}
      />
    )
    const toggles = screen.getAllByRole('button', { expanded: false })
    expect(toggles).toHaveLength(2)

    toggles[0].focus()
    await userEvent.keyboard('{Enter}')
    expect(screen.getByText('Details for Alice')).toBeInTheDocument()
    expect(screen.getAllByRole('button', { expanded: true })).toHaveLength(1)

    await userEvent.keyboard(' ')
    expect(screen.queryByText('Details for Alice')).not.toBeInTheDocument()
  })

  it('collapses when the expanded entity disappears from the list', async () => {
    const props = {
      renderMobileCard: renderCard,
      entityNameSingular: 'item',
      handleEdit: vi.fn(),
      handleDelete: vi.fn(),
      t: (key: string) => key,
    }
    const { rerender } = renderWithApp(<EntityCardList entities={entities} {...props} />)
    await userEvent.click(screen.getByText('Alice'))
    expect(screen.getByText('Details for Alice')).toBeInTheDocument()

    rerender(
      <AntApp>
        <EntityCardList entities={[{ id: 3, name: 'Carol' }]} {...props} />
      </AntApp>
    )
    rerender(
      <AntApp>
        <EntityCardList entities={entities} {...props} />
      </AntApp>
    )

    expect(screen.queryByText('Details for Alice')).not.toBeInTheDocument()
  })

  it('renders expandedRowRender content and reports expand/collapse via onExpand', async () => {
    const onExpand = vi.fn()
    renderWithApp(
      <EntityCardList
        entities={entities}
        renderMobileCard={renderCard}
        entityNameSingular="item"
        handleEdit={vi.fn()}
        handleDelete={vi.fn()}
        expandable={{
          expandedRowRender: (record) => <span>Sub-list for {record.name}</span>,
          onExpand,
        }}
        t={(key) => key}
      />
    )

    await userEvent.click(screen.getByText('Alice'))
    expect(screen.getByText('Sub-list for Alice')).toBeInTheDocument()
    expect(onExpand).toHaveBeenLastCalledWith(true, entities[0])

    await userEvent.click(screen.getByText('Alice'))
    expect(screen.queryByText('Sub-list for Alice')).not.toBeInTheDocument()
    expect(onExpand).toHaveBeenLastCalledWith(false, entities[0])
  })

  it('skips onExpand for rows that are not expandable', async () => {
    const onExpand = vi.fn()
    renderWithApp(
      <EntityCardList
        entities={entities}
        renderMobileCard={renderCard}
        entityNameSingular="item"
        handleEdit={vi.fn()}
        handleDelete={vi.fn()}
        expandable={{ rowExpandable: (record) => record.id !== 1, onExpand }}
        t={(key) => key}
      />
    )

    await userEvent.click(screen.getByText('Alice'))

    expect(onExpand).not.toHaveBeenCalled()
  })
})
