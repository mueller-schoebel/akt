import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { App } from 'antd'
import { EntityList } from './EntityList'
import type { EntityListService } from './EntityList.types'

interface Row {
  id: number
  name: string
}

const rows: Row[] = Array.from({ length: 10 }, (_, i) => ({ id: i + 1, name: `Row ${i + 1}` }))

function makeService(total = 25) {
  return {
    getAll: vi.fn().mockImplementation(async (page: number) => ({
      items: page > Math.ceil(total / 10) ? [] : rows,
      total,
      page,
      per_page: 10,
      total_pages: Math.ceil(total / 10),
    })),
    delete: vi.fn(),
  }
}

function renderList(service: EntityListService<Row>, shareSearch = false, urlKey?: string) {
  return render(
    <App>
      <EntityList<Row>
        title="Things"
        entityNameSingular="Thing"
        entityNamePlural="Things"
        service={service}
        entitiesKey="items"
        columns={[{ title: 'Name', dataIndex: 'name', key: 'name', sorter: true }]}
        searchPlaceholder="search-ph"
        shareSearch={shareSearch}
        urlKey={urlKey}
      />
    </App>
  )
}

const waitForLoaded = async () => {
  await screen.findByText('Row 1')
  await waitFor(() => expect(document.querySelector('.ant-spin-spinning')).toBeNull())
}

const params = () => new URLSearchParams(window.location.search)

describe('EntityList view state in the URL (#181)', () => {
  it('opens a link on the linked page and sorting with the first fetch', async () => {
    window.history.replaceState({}, '', '/?items.page=2&items.sort=name&items.order=desc')
    const service = makeService()
    renderList(service)
    await waitForLoaded()

    expect(service.getAll).toHaveBeenNthCalledWith(1, 2, 10, undefined, undefined, 'name', 'desc')
    expect(params().get('items.page')).toBe('2')
  })

  it('ignores invalid values and unsortable fields', async () => {
    window.history.replaceState({}, '', '/?items.page=-3&items.sort=password&items.order=up')
    const service = makeService()
    renderList(service)
    await waitForLoaded()

    expect(service.getAll).toHaveBeenNthCalledWith(
      1,
      1,
      10,
      undefined,
      undefined,
      undefined,
      undefined
    )
  })

  it('writes page changes to the URL and omits the defaults', async () => {
    renderList(makeService())
    await waitForLoaded()
    expect(window.location.search).toBe('')

    fireEvent.click(screen.getByRole('button', { name: 'Page 2' }))
    await waitFor(() => expect(params().get('items.page')).toBe('2'))
    fireEvent.click(screen.getByRole('button', { name: 'Page 1' }))
    await waitFor(() => expect(params().has('items.page')).toBe(false))
  })

  it('falls back to the last page when the linked page no longer exists', async () => {
    window.history.replaceState({}, '', '/?items.page=9')
    const service = makeService()
    renderList(service)

    await waitFor(() => expect(params().get('items.page')).toBe('3'))
  })

  it('keeps the search term, and the page of its results, out of the URL by default', async () => {
    window.history.replaceState({}, '', '/?items.q=Mustermann')
    const service = makeService()
    renderList(service)
    await waitForLoaded()
    expect(service.getAll).toHaveBeenNthCalledWith(
      1,
      1,
      10,
      undefined,
      undefined,
      undefined,
      undefined
    )

    const input = screen.getByPlaceholderText('search-ph')
    fireEvent.change(input, { target: { value: 'Erika' } })
    fireEvent.keyDown(input, { key: 'Enter', code: 'Enter', charCode: 13 })
    await waitFor(() => expect(service.getAll.mock.calls.at(-1)?.[2]).toBe('Erika'))
    fireEvent.click(await screen.findByRole('button', { name: 'Page 2' }))
    await waitFor(() => expect(service.getAll.mock.calls.at(-1)?.[0]).toBe(2))

    expect(window.location.search).not.toContain('Erika')
    expect(params().has('items.page')).toBe(false)
  })

  it('keeps the page chosen right after an Enter search when the debounce catches up', async () => {
    const service = makeService()
    renderList(service)
    await waitForLoaded()

    const input = screen.getByPlaceholderText('search-ph')
    fireEvent.change(input, { target: { value: 'Row' } })
    fireEvent.keyDown(input, { key: 'Enter', code: 'Enter', charCode: 13 })
    fireEvent.click(await screen.findByRole('button', { name: 'Page 2' }))
    await new Promise((resolve) => setTimeout(resolve, 600))

    expect(service.getAll.mock.calls.at(-1)?.[0]).toBe(2)
  })

  it('separates two lists of the same entities by urlKey', async () => {
    window.history.replaceState({}, '', '/?items.page=2&other.page=3')
    const service = makeService()
    renderList(service, false, 'other')
    await waitForLoaded()

    expect(service.getAll).toHaveBeenNthCalledWith(
      1,
      3,
      10,
      undefined,
      undefined,
      undefined,
      undefined
    )
    expect(params().get('items.page')).toBe('2')
  })

  it('shares the search term where the list opts in', async () => {
    window.history.replaceState({}, '', '/?items.q=Block&items.page=2')
    const service = makeService()
    renderList(service, true)
    await waitForLoaded()

    expect(screen.getByPlaceholderText('search-ph')).toHaveValue('Block')
    expect(service.getAll).toHaveBeenNthCalledWith(
      1,
      2,
      10,
      'Block',
      undefined,
      undefined,
      undefined
    )
    expect(params().get('items.q')).toBe('Block')
    expect(params().get('items.page')).toBe('2')
  })
})
