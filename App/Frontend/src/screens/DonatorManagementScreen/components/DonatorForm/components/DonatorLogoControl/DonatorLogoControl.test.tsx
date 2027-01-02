import { describe, it, expect } from 'vitest'
import { render, screen, waitFor, act } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { App } from 'antd'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { DonatorLogoControl } from './DonatorLogoControl'
import type { Donator } from '@shared/types/donator'

/**
 * Test wrapper providing i18n and antd App context.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

const donator = { id: 1, name: 'Test', has_logo: false } as Donator
// The antd icon adds an "upload" aria-label to the accessible name, so match by substring.
const uploadButton = () =>
  screen.getByRole('button', {
    name: (name) => name.includes(i18n.t('donators.form.logo_upload_hint', { ns: 'shared' })),
  })

describe('DonatorLogoControl', () => {
  /**
   * Registers capability and logo upload handlers and returns counters for them.
   * @param logoUpload - Value the capabilities endpoint reports for `logo_upload`.
   * @returns Counters for capability fetches and upload requests.
   */
  const mockBackend = (logoUpload: boolean) => {
    const calls = { capabilities: 0, uploads: 0 }
    const countUpload = () => {
      calls.uploads += 1
      return HttpResponse.json({ id: 1, name: 'Test', has_logo: true })
    }
    server.use(
      http.get('*/api/system/capabilities', () => {
        calls.capabilities += 1
        return HttpResponse.json({ logo_upload: logoUpload })
      }),
      http.post('*/api/donators/1/logo', countUpload),
      http.put('*/api/donators/1/logo', countUpload),
      http.get('*/api/donators/1/logo', () => new HttpResponse(new Blob(['x']), { status: 200 }))
    )
    return calls
  }

  const fileInput = (container: HTMLElement) =>
    container.querySelector('input[type="file"]') as HTMLInputElement
  const logoFile = () => new File(['x'], 'logo.png', { type: 'image/png' })

  it('enables the upload button once the fetched capability says uploads are available', async () => {
    const calls = mockBackend(true)
    render(<DonatorLogoControl donator={donator} />, { wrapper: TestWrapper })
    await waitFor(() => expect(calls.capabilities).toBeGreaterThan(0))
    // Let the hook apply the fetched value before asserting.
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0))
    })
    expect(uploadButton()).toBeEnabled()
  })

  it('uploads the selected file when uploads are available', async () => {
    const calls = mockBackend(true)
    const { container } = render(<DonatorLogoControl donator={donator} />, {
      wrapper: TestWrapper,
    })
    await waitFor(() => expect(calls.capabilities).toBeGreaterThan(0))
    await userEvent.upload(fileInput(container), logoFile())
    await waitFor(() => expect(calls.uploads).toBe(1))
  })

  it('disables the upload button and shows the reason when the scanner is unavailable', async () => {
    mockBackend(false)
    render(<DonatorLogoControl donator={donator} />, { wrapper: TestWrapper })
    await waitFor(() => {
      expect(uploadButton()).toBeDisabled()
    })
    await userEvent.hover(uploadButton().closest('span.ant-upload-wrapper')!.parentElement!)
    expect(
      await screen.findByText(i18n.t('clamav_status.logo_upload_disabled', { ns: 'shared' }))
    ).toBeInTheDocument()
  })

  it('disables the file input when the scanner is unavailable so no upload can start', async () => {
    mockBackend(false)
    const { container } = render(<DonatorLogoControl donator={donator} />, {
      wrapper: TestWrapper,
    })
    await waitFor(() => {
      expect(fileInput(container)).toBeDisabled()
    })
    // The enabled-state upload test above proves userEvent.upload would reach the backend
    // if the input were usable, so the disabled input is the gate.
  })

  it('deletes the logo once the confirmation is accepted', async () => {
    mockBackend(true)
    let deletes = 0
    server.use(
      http.delete('*/api/donators/1/logo', () => {
        deletes += 1
        return new HttpResponse(null, { status: 204 })
      })
    )
    render(<DonatorLogoControl donator={{ ...donator, has_logo: true }} />, {
      wrapper: TestWrapper,
    })
    await userEvent.click(
      screen.getByRole('button', { name: i18n.t('help.donators.logoDelete', { ns: 'shared' }) })
    )
    await userEvent.click(await screen.findByRole('button', { name: 'OK' }))
    await waitFor(() => expect(deletes).toBe(1))
  })

  it('labels the icon-only delete button and explains it on hover (AT-298)', async () => {
    mockBackend(true)
    render(<DonatorLogoControl donator={{ ...donator, has_logo: true }} />, {
      wrapper: TestWrapper,
    })
    const text = i18n.t('help.donators.logoDelete', { ns: 'shared' })
    const button = screen.getByRole('button', { name: text })
    await userEvent.hover(button)
    expect(await screen.findByRole('tooltip')).toHaveTextContent(text)
  })
})
