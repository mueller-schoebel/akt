import { describe, it, vi } from 'vitest'
import { fireEvent, render, screen, act, waitFor } from '@testing-library/react'
import { App } from 'antd'
import ticketService from '@shared/services/customer/ticketService'
import { BulkGenerateModal } from './BulkGenerateModal'

describe('BulkGenerateModal double submit (#265)', () => {
  it('generates tickets once when Enter is pressed twice', async () => {
    const generate = vi.spyOn(ticketService, 'bulkGenerate')
    render(
      <App>
        <BulkGenerateModal open year={2026} onClose={vi.fn()} onGenerated={vi.fn()} />
      </App>
    )
    const input = screen.getByRole('spinbutton')
    fireEvent.change(input, { target: { value: '5' } })
    const form = input.closest('form') as HTMLFormElement

    generate.mockReturnValue(new Promise(() => {}))
    fireEvent.submit(form)
    await waitFor(() => expect(generate).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.submit(form)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(generate).toHaveBeenCalledTimes(1)
  })
})
