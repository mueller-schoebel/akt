import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { App } from 'antd'
import { analyticsService } from '@shared/services/analytics'
import { EntityList } from './EntityList'
import type { EntityListService, FormComponentProps } from './EntityList.types'

interface Row {
  id: number
  name: string
}

const rows: Row[] = Array.from({ length: 10 }, (_, i) => ({ id: i + 1, name: `Row ${i + 1}` }))

function FakeForm({ onSuccess, onCancel }: FormComponentProps) {
  return (
    <div>
      <button onClick={onSuccess}>fake-save</button>
      <button onClick={onCancel}>fake-cancel</button>
    </div>
  )
}

function renderList(entitiesKey = 'items') {
  const service: EntityListService<Row> = {
    getAll: vi
      .fn()
      .mockResolvedValue({
        items: rows,
        widgets: rows,
        total: 25,
        page: 1,
        per_page: 10,
        total_pages: 3,
      }),
    delete: vi.fn(),
  }
  render(
    <App>
      <EntityList<Row>
        title="Things"
        entityNameSingular="Thing"
        entityNamePlural="Things"
        service={service}
        entitiesKey={entitiesKey}
        columns={[{ title: 'Name', dataIndex: 'name', key: 'name', sorter: true }]}
        searchPlaceholder="search-ph"
        FormComponent={FakeForm}
      />
    </App>
  )
}

const waitForLoaded = async () => {
  await screen.findByText('Row 1')
  await waitFor(() => expect(document.querySelector('.ant-spin-spinning')).toBeNull())
}

describe('EntityList usability tracking', () => {
  let track: ReturnType<typeof vi.spyOn>

  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        addListener: vi.fn(),
        removeListener: vi.fn(),
      })),
    })
  })
  beforeEach(() => {
    track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
  })
  afterEach(() => vi.restoreAllMocks())

  it('reports form opened, abandoned and submitted without any entity data', async () => {
    renderList()
    await waitForLoaded()

    fireEvent.click(screen.getByRole('button', { name: /plus/i }))
    expect(track).toHaveBeenLastCalledWith('form_opened', { form: 'items', mode: 'create' })
    fireEvent.click(await screen.findByText('fake-cancel'))
    expect(track).toHaveBeenLastCalledWith('form_abandoned', { form: 'items', mode: 'create' })

    fireEvent.click(screen.getByRole('button', { name: /plus/i }))
    fireEvent.click(await screen.findByText('fake-save'))
    expect(track).toHaveBeenLastCalledWith('form_submitted', { form: 'items', mode: 'create' })
    await waitForLoaded()
  })

  it('reports search use once per search session and never the search text', async () => {
    renderList()
    await waitForLoaded()
    const input = screen.getByPlaceholderText('search-ph')

    fireEvent.change(input, { target: { value: 'Mustermann' } })
    await waitFor(() => expect(track).toHaveBeenCalledWith('list_search_used', { list: 'items' }))
    fireEvent.change(input, { target: { value: 'Mustermann Max' } })
    await new Promise((r) => setTimeout(r, 600))
    expect(track.mock.calls.filter(([n]) => n === 'list_search_used')).toHaveLength(1)
    expect(JSON.stringify(track.mock.calls)).not.toContain('Mustermann')

    fireEvent.change(input, { target: { value: '' } })
    await new Promise((r) => setTimeout(r, 600))
    fireEvent.change(input, { target: { value: 'x' } })
    await waitFor(() =>
      expect(track.mock.calls.filter(([n]) => n === 'list_search_used')).toHaveLength(2)
    )
    await waitForLoaded()
  })

  it('reports sort changes with a whitelisted column key', async () => {
    renderList()
    await waitForLoaded()
    fireEvent.click(document.querySelector('th.ant-table-column-has-sorters') as Element)
    expect(track).toHaveBeenCalledWith('list_sort_changed', {
      list: 'items',
      sort_key: 'name',
      sort_order: 'asc',
    })
    await waitForLoaded()
  })

  it('reports page changes as a bucket, not the page number', async () => {
    renderList()
    await waitForLoaded()
    // antd 6.7 moved the page click handler from the <li title> onto the inner page link.
    fireEvent.click(screen.getByRole('button', { name: 'Page 2' }))
    expect(track).toHaveBeenCalledWith('list_page_changed', { list: 'items', page_bucket: '1-3' })
    await waitForLoaded()
  })

  it('tracks nothing for lists outside the catalog', async () => {
    renderList('widgets')
    await waitForLoaded()
    fireEvent.click(document.querySelector('th.ant-table-column-has-sorters') as Element)
    fireEvent.click(screen.getByRole('button', { name: /plus/i }))
    expect(track).not.toHaveBeenCalled()
    await waitForLoaded()
  })
})
