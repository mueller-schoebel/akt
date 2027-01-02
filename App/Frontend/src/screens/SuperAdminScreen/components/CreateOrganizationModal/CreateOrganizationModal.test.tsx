import { afterEach, describe, it, expect, vi, beforeAll } from 'vitest'
import { act, render, screen, waitFor, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { CreateOrganizationModal } from './CreateOrganizationModal'
import { organizationService } from '@shared/services/organization'

/**
 * Test wrapper providing the i18n and Ant Design `App` context the modal
 * needs for its `message` calls.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

// First in the file: a later test's leftover slug check can still submit after its test.
describe('CreateOrganizationModal double submit (#265)', () => {
  afterEach(() => vi.restoreAllMocks())

  it('creates one organization on a double click', async () => {
    vi.spyOn(organizationService, 'checkSlugAvailable').mockResolvedValue(true)
    const create = vi.spyOn(organizationService, 'create')
    render(<CreateOrganizationModal open onCancel={vi.fn()} onSuccess={vi.fn()} />, {
      wrapper: TestWrapper,
    })
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Verein' } })
    fireEvent.change(screen.getByLabelText(/^Slug/, { selector: 'input' }), {
      target: { value: 'verein' },
    })
    fireEvent.change(screen.getByLabelText('Admin-Benutzername'), { target: { value: 'chef' } })
    fireEvent.change(screen.getByLabelText('Admin-E-Mail-Adresse'), {
      target: { value: 'chef@example.com' },
    })
    const button = screen.getByRole('button', { name: /OK/ })

    // The slug check waits 400 ms before it asks the server.
    create.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(create).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 700)))
    expect(create).toHaveBeenCalledTimes(1)
  })

  it('stays usable when the slug is edited while the click is still being checked', async () => {
    vi.spyOn(organizationService, 'checkSlugAvailable').mockResolvedValue(true)
    const create = vi.spyOn(organizationService, 'create').mockRejectedValue(new Error('offline'))
    render(<CreateOrganizationModal open onCancel={vi.fn()} onSuccess={vi.fn()} />, {
      wrapper: TestWrapper,
    })
    const slug = screen.getByLabelText(/^Slug/, { selector: 'input' })
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Verein' } })
    fireEvent.change(slug, { target: { value: 'verein' } })
    fireEvent.change(screen.getByLabelText('Admin-Benutzername'), { target: { value: 'chef' } })
    fireEvent.change(screen.getByLabelText('Admin-E-Mail-Adresse'), {
      target: { value: 'chef@example.com' },
    })

    fireEvent.click(screen.getByRole('button', { name: /OK/ }))
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)))
    fireEvent.change(slug, { target: { value: 'verein-2' } })
    await act(() => new Promise((resolve) => setTimeout(resolve, 600)))
    expect(create).not.toHaveBeenCalled()
    // The replaced check must not leave its message behind.
    expect(screen.queryByText(/bereits von einer anderen Organisation/)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /OK/ }))

    await waitFor(() => expect(create).toHaveBeenCalledTimes(1), { timeout: 3000 })
  })
})

describe('CreateOrganizationModal', () => {
  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  })

  it('renders name, slug, admin_username, admin_email fields and no password field', () => {
    render(<CreateOrganizationModal open onCancel={vi.fn()} onSuccess={vi.fn()} />, {
      wrapper: TestWrapper,
    })

    expect(screen.getByLabelText('Name')).toBeInTheDocument()
    expect(screen.getByLabelText(/^Slug/, { selector: 'input' })).toBeInTheDocument()
    expect(screen.getByLabelText('Admin-Benutzername')).toBeInTheDocument()
    expect(screen.getByLabelText('Admin-E-Mail-Adresse')).toBeInTheDocument()
    expect(screen.queryByLabelText(/passwort/i)).toBeNull()
  })

  it('submits the form without a password field and reveals the temp password once on success', async () => {
    let capturedBody: Record<string, unknown> | null = null
    server.use(
      http.post('*/api/admin/organizations', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(
          {
            organization: {
              id: '33333333-3333-3333-3333-333333333333',
              name: capturedBody.name,
              slug: capturedBody.slug,
              created_at: '2026-07-24T00:00:00Z',
              deleted_at: null,
            },
            admin: {
              id: 99,
              username: capturedBody.admin_username,
              email: capturedBody.admin_email,
              role: 'admin',
              is_active: true,
              created_at: '2026-07-24T00:00:00Z',
            },
            temp_password: 'One-Time-Pass-123',
          },
          { status: 201 }
        )
      })
    )

    const onSuccess = vi.fn()
    render(<CreateOrganizationModal open onCancel={vi.fn()} onSuccess={onSuccess} />, {
      wrapper: TestWrapper,
    })
    const user = userEvent.setup()

    await user.type(screen.getByLabelText('Name'), 'Neuer Verein')
    await user.type(screen.getByLabelText(/^Slug/, { selector: 'input' }), 'neuer-verein')
    await user.type(screen.getByLabelText('Admin-Benutzername'), 'neueradmin')
    await user.type(screen.getByLabelText('Admin-E-Mail-Adresse'), 'admin@neuer-verein.example.com')

    await user.click(screen.getByRole('button', { name: /OK/i }))

    await waitFor(() => {
      expect(capturedBody).toEqual({
        name: 'Neuer Verein',
        slug: 'neuer-verein',
        admin_username: 'neueradmin',
        admin_email: 'admin@neuer-verein.example.com',
      })
    })
    expect(capturedBody).not.toHaveProperty('password')
    expect(capturedBody).not.toHaveProperty('admin_password')

    await waitFor(() => {
      expect(screen.getByText('Organisation erstellt')).toBeInTheDocument()
    })
    expect(screen.getByText('One-Time-Pass-123')).toBeInTheDocument()
    expect(onSuccess).toHaveBeenCalled()
  })

  it('shows validation errors and does not submit when required fields are empty', async () => {
    let createCalled = false
    server.use(
      http.post('*/api/admin/organizations', () => {
        createCalled = true
        return HttpResponse.json({}, { status: 201 })
      })
    )

    render(<CreateOrganizationModal open onCancel={vi.fn()} onSuccess={vi.fn()} />, {
      wrapper: TestWrapper,
    })
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: /OK/i }))

    await waitFor(() => {
      expect(screen.getByText('Bitte geben Sie einen Namen ein.')).toBeInTheDocument()
    })
    expect(createCalled).toBe(false)
  })

  it('dismissing the temp password result clears it so it is not shown again', async () => {
    server.use(
      http.post('*/api/admin/organizations', () => {
        return HttpResponse.json(
          {
            organization: {
              id: '44444444-4444-4444-4444-444444444444',
              name: 'X',
              slug: 'x',
              created_at: '2026-07-24T00:00:00Z',
              deleted_at: null,
            },
            admin: {
              id: 1,
              username: 'x',
              email: 'x@example.com',
              role: 'admin',
              is_active: true,
              created_at: '2026-07-24T00:00:00Z',
            },
            temp_password: 'Never-Shown-Twice',
          },
          { status: 201 }
        )
      })
    )

    render(<CreateOrganizationModal open onCancel={vi.fn()} onSuccess={vi.fn()} />, {
      wrapper: TestWrapper,
    })
    const user = userEvent.setup()

    await user.type(screen.getByLabelText('Name'), 'X')
    await user.type(screen.getByLabelText(/^Slug/, { selector: 'input' }), 'x')
    await user.type(screen.getByLabelText('Admin-Benutzername'), 'x')
    await user.type(screen.getByLabelText('Admin-E-Mail-Adresse'), 'x@example.com')
    await user.click(screen.getByRole('button', { name: /OK/i }))

    await waitFor(() => {
      expect(screen.getByText('Never-Shown-Twice')).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: 'Schließen' }))

    await waitFor(() => {
      expect(screen.queryByText('Never-Shown-Twice')).toBeNull()
    })
  })

  it('shows a taken-slug error and blocks submission when the slug is already in use', async () => {
    let createCalled = false
    server.use(
      http.get('*/api/admin/organizations/check-slug/*', () => {
        return HttpResponse.json({ available: false })
      }),
      http.post('*/api/admin/organizations', () => {
        createCalled = true
        return HttpResponse.json({}, { status: 201 })
      })
    )

    render(<CreateOrganizationModal open onCancel={vi.fn()} onSuccess={vi.fn()} />, {
      wrapper: TestWrapper,
    })
    const user = userEvent.setup()

    await user.type(screen.getByLabelText('Name'), 'Neuer Verein')
    await user.type(screen.getByLabelText(/^Slug/, { selector: 'input' }), 'schon-vergeben')
    await user.type(screen.getByLabelText('Admin-Benutzername'), 'neueradmin')
    await user.type(screen.getByLabelText('Admin-E-Mail-Adresse'), 'admin@neuer-verein.example.com')

    await user.click(screen.getByRole('button', { name: /OK/i }))

    await waitFor(
      () => {
        expect(
          screen.getByText('Dieses Slug wird bereits von einer anderen Organisation verwendet.')
        ).toBeInTheDocument()
      },
      { timeout: 2000 }
    )
    expect(createCalled).toBe(false)
  })
})
