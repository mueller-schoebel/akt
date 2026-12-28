import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ColumnsType } from 'antd/es/table'
import { EntityCardSortSelect } from './EntityCardSortSelect'

interface Row {
  id: number
}

const columns: ColumnsType<Row> = [
  { title: 'Name', key: 'name', sorter: true },
  { title: 'Email', key: 'email', sorter: true },
  { title: 'Notes', key: 'notes' },
]

const t = ((key: string) => key) as never

describe('EntityCardSortSelect', () => {
  it('renders nothing when no column is sortable', () => {
    const { container } = render(
      <EntityCardSortSelect
        columns={[{ title: 'Notes', key: 'notes' }]}
        sortControl={{ setSort: vi.fn() }}
        t={t}
      />
    )
    expect(container).toBeEmptyDOMElement()
  })

  it('offers only sortable columns and applies the chosen field ascending', async () => {
    const setSort = vi.fn()
    render(<EntityCardSortSelect columns={columns} sortControl={{ setSort }} t={t} />)

    await userEvent.click(screen.getByRole('combobox'))
    expect(screen.queryByText('Notes')).not.toBeInTheDocument()
    await userEvent.click(screen.getByText('Email'))

    expect(setSort).toHaveBeenCalledWith('email', 'asc')
  })

  it('toggles the direction of the active sort', async () => {
    const setSort = vi.fn()
    render(
      <EntityCardSortSelect
        columns={columns}
        sortControl={{ sortBy: 'name', sortOrder: 'asc', setSort }}
        t={t}
      />
    )

    await userEvent.click(screen.getByRole('button', { name: 'entity_list.sort_ascending' }))

    expect(setSort).toHaveBeenCalledWith('name', 'desc')
  })

  it('disables the direction toggle while no field is selected', () => {
    render(<EntityCardSortSelect columns={columns} sortControl={{ setSort: vi.fn() }} t={t} />)
    expect(screen.getByRole('button', { name: 'entity_list.sort_ascending' })).toBeDisabled()
  })
})
