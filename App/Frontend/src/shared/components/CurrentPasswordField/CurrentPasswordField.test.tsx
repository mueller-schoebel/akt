import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { Form } from 'antd'
import i18n from '@shared/i18n/i18n'
import { CurrentPasswordField } from './CurrentPasswordField'

function Harness({ onFinish }: { onFinish: (values: Record<string, unknown>) => void }) {
  const [form] = Form.useForm()
  return (
    <Form form={form} onFinish={onFinish}>
      <CurrentPasswordField t={i18n.t.bind(i18n)} />
      <button type="submit">submit</button>
    </Form>
  )
}

describe('CurrentPasswordField', () => {
  it('renders the translated label and hint', () => {
    render(<Harness onFinish={() => {}} />)

    expect(screen.getByLabelText('Ihr aktuelles Passwort')).toHaveAttribute(
      'autocomplete',
      'current-password'
    )
    expect(screen.getByText(/betrifft Administratorrechte/)).toBeInTheDocument()
  })

  it('is required', async () => {
    const submitted: Record<string, unknown>[] = []
    render(<Harness onFinish={(values) => submitted.push(values)} />)

    fireEvent.click(screen.getByRole('button', { name: 'submit' }))

    expect(
      await screen.findByText('Bitte geben Sie Ihr aktuelles Passwort ein.')
    ).toBeInTheDocument()
    expect(submitted).toHaveLength(0)
  })

  it('submits its value as current_password', async () => {
    const submitted: Record<string, unknown>[] = []
    render(<Harness onFinish={(values) => submitted.push(values)} />)

    fireEvent.change(screen.getByLabelText('Ihr aktuelles Passwort'), {
      target: { value: 'AdminPass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'submit' }))

    await waitFor(() => expect(submitted).toEqual([{ current_password: 'AdminPass123!' }]))
  })
})
