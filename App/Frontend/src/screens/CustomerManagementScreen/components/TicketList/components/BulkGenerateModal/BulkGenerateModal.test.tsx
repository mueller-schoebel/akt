import { describe, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { App } from 'antd'
import ticketService from '@shared/services/customer/ticketService'
import { BulkGenerateModal } from './BulkGenerateModal'
import { expectSubmittedOnce } from '@/tests/expectSubmittedOnce'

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

    await expectSubmittedOnce(generate, () => fireEvent.submit(form))
  })
})
