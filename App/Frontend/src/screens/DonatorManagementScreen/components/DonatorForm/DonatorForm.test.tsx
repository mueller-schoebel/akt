import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { App } from 'antd'
import { analyticsService } from '@shared/services/analytics'
import { DonatorForm } from './DonatorForm'
import type { Donator } from '@shared/types/donator'
import { donatorService } from '@shared/services/donator'

/**
 * Wraps DonatorForm with the antd App context it needs for App.useApp().
 * @param root0 - Component props
 * @param root0.children - The elements to render inside the antd App context
 * @returns The wrapped children
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return <App>{children}</App>
}

const editingDonator: Donator = {
  id: 1,
  name: 'Test Donator',
  has_logo: false,
  raffle_items_on_single_day: false,
  created_at: '',
  updated_at: '',
}

describe('DonatorForm', () => {
  const onSuccess = vi.fn()
  const onCancel = vi.fn()

  beforeEach(() => {
    onSuccess.mockClear()
    onCancel.mockClear()
  })

  it('renders the website URL field and validates an invalid URL', async () => {
    render(
      <TestWrapper>
        <DonatorForm donator={editingDonator} onSuccess={onSuccess} onCancel={onCancel} />
      </TestWrapper>
    )
    const input = screen.getByLabelText('Website (optional)')
    await userEvent.type(input, 'not-a-url')
    fireEvent.blur(input)
    await waitFor(() => {
      expect(screen.getByText('Bitte eine gültige URL eingeben')).toBeInTheDocument()
    })
  })

  it('uploads a logo for an existing donator', async () => {
    server.use(
      http.post('*/api/donators/1/logo', () =>
        HttpResponse.json({ success: true, data: { ...editingDonator, has_logo: true } })
      )
    )
    render(
      <TestWrapper>
        <DonatorForm donator={editingDonator} onSuccess={onSuccess} onCancel={onCancel} />
      </TestWrapper>
    )
    const file = new File(['x'], 'logo.png', { type: 'image/png' })
    const input = screen.getByTestId('donator-logo-input')
    await userEvent.upload(input, file)

    await waitFor(() => {
      expect(screen.getByText('Logo hochgeladen')).toBeInTheDocument()
    })
  })

  it('refreshes the displayed logo image when replacing an existing logo', async () => {
    const donatorWithLogo: Donator = { ...editingDonator, has_logo: true }
    let getLogoCallCount = 0
    server.use(
      http.post('*/api/donators/1/logo', () =>
        HttpResponse.json({ success: true, data: donatorWithLogo })
      ),
      http.get('*/api/donators/1/logo', () => {
        getLogoCallCount += 1
        const body = getLogoCallCount === 1 ? 'first-logo-bytes' : 'second-logo-bytes'
        return new HttpResponse(body, { headers: { 'Content-Type': 'image/png' } })
      })
    )
    const objectUrls = ['blob:first-url', 'blob:second-url']
    const createObjectURLSpy = vi
      .spyOn(URL, 'createObjectURL')
      .mockImplementation(() => objectUrls.shift() ?? 'blob:unexpected-url')

    const { container } = render(
      <TestWrapper>
        <DonatorForm donator={donatorWithLogo} onSuccess={onSuccess} onCancel={onCancel} />
      </TestWrapper>
    )

    // Query via the avatar's own <img> (icon spans also carry role="img", so
    // scope to the avatar to avoid matching those instead).
    const getAvatarImgSrc = () =>
      container.querySelector('.ant-avatar img')?.getAttribute('src') ?? null

    // Initial render already has has_logo=true, so the hook fetches once on mount.
    await waitFor(() => expect(getAvatarImgSrc()).toBe('blob:first-url'))

    // Replace the existing logo with a new one.
    const file = new File(['y'], 'logo2.png', { type: 'image/png' })
    const input = screen.getByTestId('donator-logo-input')
    await userEvent.upload(input, file)

    await waitFor(() => {
      expect(screen.getByText('Logo hochgeladen')).toBeInTheDocument()
    })
    await waitFor(() => expect(getAvatarImgSrc()).toBe('blob:second-url'))
    expect(getLogoCallCount).toBe(2)

    createObjectURLSpy.mockRestore()
  })

  it('does not call onSuccess (and thus does not close the form) after a logo upload', async () => {
    server.use(
      http.post('*/api/donators/1/logo', () =>
        HttpResponse.json({ success: true, data: { ...editingDonator, has_logo: true } })
      )
    )
    render(
      <TestWrapper>
        <DonatorForm donator={editingDonator} onSuccess={onSuccess} onCancel={onCancel} />
      </TestWrapper>
    )
    const file = new File(['x'], 'logo.png', { type: 'image/png' })
    const input = screen.getByTestId('donator-logo-input')
    await userEvent.upload(input, file)

    await waitFor(() => {
      expect(screen.getByText('Logo hochgeladen')).toBeInTheDocument()
    })
    expect(onSuccess).not.toHaveBeenCalled()
  })

  it('does not show the logo control for a new (unsaved) donator', () => {
    render(
      <TestWrapper>
        <DonatorForm onSuccess={onSuccess} onCancel={onCancel} />
      </TestWrapper>
    )
    expect(screen.queryByTestId('donator-logo-input')).not.toBeInTheDocument()
  })

  it('sends empty strings instead of null for unset optional fields when editing', async () => {
    const donatorWithNullFields = {
      ...editingDonator,
      id: 4,
      name: 'Blumen Huber',
      street: null,
      house_number: null,
      city: null,
      postal_code: null,
      phone: null,
      email: null,
      notes: null,
    } as unknown as Donator
    let body: Record<string, unknown> | undefined
    server.use(
      http.put('*/api/donators/4', async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...donatorWithNullFields, ...body })
      })
    )
    render(
      <TestWrapper>
        <DonatorForm donator={donatorWithNullFields} onSuccess={onSuccess} onCancel={onCancel} />
      </TestWrapper>
    )
    await userEvent.type(screen.getByDisplayValue('Blumen Huber'), ' GmbH')
    await userEvent.click(screen.getByRole('button', { name: /aktualisieren|update/i }))
    await waitFor(() => expect(onSuccess).toHaveBeenCalled())
    for (const key of [
      'street',
      'house_number',
      'city',
      'postal_code',
      'phone',
      'email',
      'notes',
    ]) {
      expect(body?.[key]).toBe('')
    }
  })

  it('reports a validation failure without field names or values (AT-268)', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    render(
      <TestWrapper>
        <DonatorForm onSuccess={onSuccess} onCancel={onCancel} />
      </TestWrapper>
    )
    fireEvent.click(screen.getByRole('button', { name: /Erstellen/ }))
    await waitFor(() =>
      expect(track).toHaveBeenCalledWith('form_validation_failed', {
        form: 'donators',
        fields_invalid_bucket: '1-3',
      })
    )
    vi.restoreAllMocks()
  })
})

describe('DonatorForm double submit (#265)', () => {
  it('creates one donator on a double click', async () => {
    const create = vi.spyOn(donatorService, 'createDonator')
    render(
      <TestWrapper>
        <DonatorForm onSuccess={vi.fn()} onCancel={vi.fn()} />
      </TestWrapper>
    )
    fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: 'Firma' } })
    const button = screen.getByRole('button', { name: /Erstellen/ })

    create.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(create).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(create).toHaveBeenCalledTimes(1)
  })
})
