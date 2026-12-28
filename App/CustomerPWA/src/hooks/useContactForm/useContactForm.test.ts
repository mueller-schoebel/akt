/**
 * useContactForm hook tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import { useContactForm } from './useContactForm'

describe('useContactForm', () => {
  it('loads the contact on mount and reflects it in values', async () => {
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: 'Erika',
          last_name: 'Muster',
          street: 'Teststr. 1',
          city: 'Berlin',
          postal_code: '10115',
          email: 'erika@example.com',
          pending_contact_change: null,
        })
      )
    )
    const rememberEmail = vi.fn()

    const { result } = renderHook(() => useContactForm('test-org', 'token', rememberEmail))

    await waitFor(() => expect(result.current.initialLoadDone).toBe(true))

    expect(result.current.values.firstName).toBe('Erika')
    expect(result.current.loadError).toBeNull()
    expect(rememberEmail).toHaveBeenCalledWith('erika@example.com')
  })

  it('surfaces a load failure and clears it on retry', async () => {
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({ error_code: 'server_error' }, { status: 500 })
      )
    )

    const { result } = renderHook(() => useContactForm('test-org', 'token', vi.fn()))

    await waitFor(() => expect(result.current.initialLoadDone).toBe(true))
    expect(result.current.loadError).not.toBeNull()

    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      )
    )
    act(() => result.current.handleRetry())

    await waitFor(() => expect(result.current.loadError).toBeNull())
  })

  it('does nothing until both orgSlug and accessToken are known', () => {
    const { result } = renderHook(() => useContactForm(undefined, null, vi.fn()))

    expect(result.current.initialLoadDone).toBe(false)
    expect(result.current.contact).toBeNull()
  })
})
