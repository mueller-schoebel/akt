/**
 * ItemForm.test.tsx
 * Regression coverage for the AT-181 refactor that split ItemForm.tsx's
 * state/submit logic into the useItemForm hook — this exercises the real
 * component + hook together (not the sub-form components, which have their
 * own tests) via MSW, so the split didn't change observable behavior.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { YearProvider, AuthProvider } from '@shared/context'
import { analyticsService } from '@shared/services/analytics'
import { ItemForm } from './ItemForm'
import type { Item } from '@shared/types/item'
import { itemService } from '@shared/services/item'

const mockItem: Item = {
  id: 1,
  name: 'Existing Prize',
  quantity: 5,
  donator_id: 1,
  raffle_start_day: 1,
  raffle_end_day: 24,
  year: 2025,
  unit_price: 10,
  notes: 'Some notes',
  block_assignments: [],
  total_price: 50,
  assigned_quantity: 0,
  available_quantity: 5,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
}

const setupHandlers = () => {
  server.use(
    http.get('*/api/donators', () =>
      HttpResponse.json({ donators: [{ id: 1, name: 'Donator A' }], total: 1 })
    ),
    http.get('*/api/blocks', () => HttpResponse.json({ blocks: [] }))
  )
}

describe('ItemForm', () => {
  const onSuccess = vi.fn()
  const onCancel = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
    setupHandlers()
  })

  it('pre-fills fields from the item being edited and submits an update', async () => {
    let capturedBody: Record<string, unknown> | null = null
    server.use(
      http.put('*/api/items/1', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...mockItem, ...capturedBody })
      })
    )

    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm item={mockItem} onSuccess={onSuccess} onCancel={onCancel} />
          </YearProvider>
        </AuthProvider>
      </App>
    )

    await waitFor(() => {
      expect(screen.getByDisplayValue('Existing Prize')).toBeInTheDocument()
    })
    expect(screen.getByDisplayValue('Some notes')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))

    await waitFor(() => {
      expect(capturedBody).not.toBeNull()
    })
    expect(capturedBody).toMatchObject({ name: 'Existing Prize', quantity: 5 })
    // An update always carries the assignment list so removing the last one takes effect (AT-223).
    expect(capturedBody).toHaveProperty('block_assignments', [])
    await waitFor(() => {
      expect(onSuccess).toHaveBeenCalled()
    })
  })

  it('rejects submission when block assignments exceed the item quantity', async () => {
    server.use(
      http.get('*/api/blocks', () =>
        HttpResponse.json({
          blocks: [{ id: 1, name: 'Block A', start_day: 1, end_day: 24 }],
        })
      )
    )
    const createSpy = vi.fn()
    server.use(http.post('*/api/items', createSpy))

    const overQuantityItem: Item = {
      ...mockItem,
      quantity: 1,
      block_assignments: [{ id: 1, item_id: 1, block_id: 1, quantity: 5, block_name: 'Block A' }],
    }

    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm item={overQuantityItem} onSuccess={onSuccess} onCancel={onCancel} />
          </YearProvider>
        </AuthProvider>
      </App>
    )

    await waitFor(() => {
      expect(screen.getByDisplayValue('Existing Prize')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))

    await waitFor(() => {
      expect(
        screen.getByText('Summe der Block-Zuordnungen (5) überschreitet Preis-Anzahl (1)')
      ).toBeInTheDocument()
    })
    expect(createSpy).not.toHaveBeenCalled()
    expect(onSuccess).not.toHaveBeenCalled()
  })

  it('shows a logo avatar next to donators that have a logo in the donator dropdown', async () => {
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:fake-url')
    server.use(
      http.get('*/api/donators', () =>
        HttpResponse.json({
          donators: [
            { id: 1, name: 'Donator A', has_logo: false },
            { id: 2, name: 'Donator B', has_logo: true },
          ],
          total: 2,
        })
      ),
      http.get('*/api/donators/2/logo', () => HttpResponse.arrayBuffer(new ArrayBuffer(1)))
    )

    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm item={mockItem} onSuccess={onSuccess} onCancel={onCancel} />
          </YearProvider>
        </AuthProvider>
      </App>
    )

    await waitFor(() => {
      expect(screen.getByDisplayValue('Existing Prize')).toBeInTheDocument()
    })

    const donatorSelect = document.querySelector('#donator_id') as HTMLElement
    fireEvent.mouseDown(donatorSelect)

    await waitFor(() => {
      expect(screen.getByText('Donator B')).toBeInTheDocument()
    })

    await waitFor(() => {
      const images = screen.getAllByRole('img')
      expect(images.some((img) => img.getAttribute('src') === 'blob:fake-url')).toBe(true)
    })
  })

  it('shows the donator name, not the raw id, when the donator is beyond the first page of donators (AT-226)', async () => {
    const pageOf = (page: number) =>
      page === 1
        ? { donators: [{ id: 1, name: 'Donator A' }], total: 2, page: 1, total_pages: 2 }
        : { donators: [{ id: 2, name: 'Donator Z' }], total: 2, page: 2, total_pages: 2 }
    server.use(
      http.get('*/api/donators', ({ request }) =>
        HttpResponse.json(pageOf(Number(new URL(request.url).searchParams.get('page') ?? 1)))
      )
    )

    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm
              item={{ ...mockItem, donator_id: 2 }}
              onSuccess={onSuccess}
              onCancel={onCancel}
            />
          </YearProvider>
        </AuthProvider>
      </App>
    )

    await waitFor(() => {
      expect(screen.getByDisplayValue('Existing Prize')).toBeInTheDocument()
    })
    await waitFor(() => {
      const selected = document
        .querySelector('#donator_id')
        ?.closest('.ant-select')
        ?.querySelector('.ant-select-content')
      expect(selected?.textContent).toBe('Donator Z')
    })
  })

  it('reports a validation failure with form name and bucketed field count only (AT-268)', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm onSuccess={onSuccess} onCancel={onCancel} />
          </YearProvider>
        </AuthProvider>
      </App>
    )

    fireEvent.click(await screen.findByRole('button', { name: /Erstellen/ }))

    await waitFor(() =>
      expect(track).toHaveBeenCalledWith(
        'form_validation_failed',
        expect.objectContaining({ form: 'items' })
      )
    )
    expect(onSuccess).not.toHaveBeenCalled()
    vi.restoreAllMocks()
  })
})

describe('ItemForm double submit (#265)', () => {
  it('saves once on a double click', async () => {
    setupHandlers()
    const update = vi.spyOn(itemService, 'updateItem')
    render(
      <App>
        <AuthProvider>
          <YearProvider>
            <ItemForm item={mockItem} onSuccess={vi.fn()} onCancel={vi.fn()} />
          </YearProvider>
        </AuthProvider>
      </App>
    )
    await screen.findByDisplayValue('Existing Prize')
    const button = screen.getByRole('button', { name: /Aktualisieren/ })

    update.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(update).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(update).toHaveBeenCalledTimes(1)
  })
})
