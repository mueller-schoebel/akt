import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { App } from 'antd'
import { YearProvider } from '@shared/context'
import { analyticsService } from '@shared/services/analytics'
import WinningNumberForm from './WinningNumberForm'
import { customerService } from '@shared/services/customer'
import { expectSubmittedOnce } from '@/tests/expectSubmittedOnce'

afterEach(() => vi.restoreAllMocks())

describe('WinningNumberForm usability tracking (AT-268)', () => {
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

  it('reports a validation failure without the entered winning number', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    render(
      <App>
        <YearProvider>
          <WinningNumberForm customerId={7} onSuccess={vi.fn()} onCancel={vi.fn()} />
        </YearProvider>
      </App>
    )

    fireEvent.click(screen.getByRole('button', { name: /Hinzufügen/ }))

    await waitFor(() =>
      expect(track).toHaveBeenCalledWith(
        'form_validation_failed',
        expect.objectContaining({ form: 'winning_numbers' })
      )
    )
    expect(JSON.stringify(track.mock.calls)).not.toContain('7')
  })

  it('explains that a blank ticket is taken over (#234)', () => {
    render(
      <App>
        <YearProvider>
          <WinningNumberForm customerId={7} onSuccess={vi.fn()} onCancel={vi.fn()} />
        </YearProvider>
      </App>
    )

    expect(screen.getByText(/Ein freies Los wird diesem Kunden zugeordnet/)).toBeInTheDocument()
  })
})

describe('WinningNumberForm double submit (#265)', () => {
  it('adds one winning number on a double click', async () => {
    const add = vi.spyOn(customerService, 'addWinningNumber')
    render(
      <App>
        <YearProvider>
          <WinningNumberForm customerId={7} onSuccess={vi.fn()} onCancel={vi.fn()} />
        </YearProvider>
      </App>
    )
    fireEvent.change(screen.getByLabelText(/Gewinnzahl|Losnummer|Nummer/, { selector: 'input' }), {
      target: { value: '5' },
    })
    const button = screen.getByRole('button', { name: /Hinzufügen/ })

    await expectSubmittedOnce(add, () => fireEvent.click(button))
  })
})
