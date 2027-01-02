import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Form } from 'antd'
import i18n from '@shared/i18n/i18n'
import type { YearMetadataFormData } from '@shared/types'
import { YearMetadataForm } from './YearMetadataForm'

/**
 * Renders the form with its own antd form instance.
 * @returns The form under test.
 */
function Harness() {
  const [form] = Form.useForm<YearMetadataFormData>()
  return (
    <YearMetadataForm
      form={form}
      saving={false}
      exists={false}
      onSubmit={vi.fn()}
      onReset={vi.fn()}
      t={i18n.t.bind(i18n)}
    />
  )
}

describe('YearMetadataForm help tooltips', () => {
  it('explains each field with a keyboard-reachable help button (AT-295)', async () => {
    render(<Harness />)

    const buttons = screen.getAllByRole('button', { name: 'Hilfe' })
    expect(buttons).toHaveLength(3)
    await userEvent.hover(buttons[0]!)

    expect(await screen.findByRole('tooltip')).toHaveTextContent(/automatisch angelegt/)
  })
})
