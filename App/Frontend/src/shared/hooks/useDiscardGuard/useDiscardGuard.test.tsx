import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { App, Form, Input } from 'antd'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { EntityListFormModal } from '@components/EntityList/EntityListFormModal'
import { useMarkDirty } from './discardGuardContext'

// The desktop dialog; below 768px the same handler sits on the drawer's back arrow.
vi.mock('@shared/hooks/useIsMobile', () => ({
  useIsMobile: () => ({ isMobile: false, isTablet: false }),
}))

/**
 * A form as the entity forms are built: pre-filled, reporting user edits.
 * @param props - Form props.
 * @param props.onCancel - The Cancel button's handler.
 * @param props.onSuccess - Called when saved.
 * @returns The form.
 */
function TestForm({ onCancel, onSuccess }: { onCancel: () => void; onSuccess: () => void }) {
  const markDirty = useMarkDirty()
  const [form] = Form.useForm()
  return (
    <Form form={form} initialValues={{ name: 'Alt' }} onValuesChange={markDirty}>
      <Form.Item name="name" label="Name">
        <Input />
      </Form.Item>
      <button type="button" onClick={onCancel}>
        form-cancel
      </button>
      <button type="button" onClick={onSuccess}>
        form-save
      </button>
    </Form>
  )
}

/**
 * Renders the shared form dialog of the entity lists.
 * @param onSuccess - Save callback.
 * @returns The cancel callback.
 */
function renderModal(onSuccess = vi.fn()) {
  const onCancel = vi.fn()
  render(
    <I18nextProvider i18n={i18n}>
      <App>
        <EntityListFormModal
          title="Bearbeiten"
          open
          onCancel={onCancel}
          width={500}
          FormComponent={TestForm}
          formEntityPropName="entity"
          onSuccess={onSuccess}
        />
      </App>
    </I18nextProvider>
  )
  return onCancel
}

const type = () => fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Neu' } })
const pressEscape = () =>
  fireEvent.keyDown(screen.getByLabelText('Name'), { key: 'Escape', keyCode: 27 })
const clickOutside = () => {
  const wrap = document.querySelector('.ant-modal-wrap')!
  fireEvent.mouseDown(wrap)
  fireEvent.mouseUp(wrap)
  fireEvent.click(wrap)
}

describe('useDiscardGuard', () => {
  it.each([
    ['Escape', pressEscape],
    ['a click outside', clickOutside],
    ['the close button', () => fireEvent.click(screen.getByRole('button', { name: 'Close' }))],
    ['the Cancel button', () => fireEvent.click(screen.getByText('form-cancel'))],
  ])('closes an untouched form at once on %s', (_, dismiss) => {
    const onCancel = renderModal()

    dismiss()

    expect(onCancel).toHaveBeenCalledTimes(1)
    expect(screen.queryByText('Änderungen verwerfen?')).not.toBeInTheDocument()
  })

  it.each([
    ['Escape', pressEscape],
    ['a click outside', clickOutside],
    ['the Cancel button', () => fireEvent.click(screen.getByText('form-cancel'))],
  ])('asks before a changed form is closed by %s', async (_, dismiss) => {
    const onCancel = renderModal()
    type()

    dismiss()

    expect(await screen.findAllByText('Änderungen verwerfen?')).not.toHaveLength(0)
    expect(onCancel).not.toHaveBeenCalled()
  })

  it('keeps the input when editing continues', async () => {
    const onCancel = renderModal()
    type()
    pressEscape()

    fireEvent.click(await screen.findByRole('button', { name: 'Weiter bearbeiten' }))

    expect(onCancel).not.toHaveBeenCalled()
    expect(screen.getByLabelText('Name')).toHaveValue('Neu')
  })

  it('closes once the user discards', async () => {
    const onCancel = renderModal()
    type()
    pressEscape()

    fireEvent.click(await screen.findByRole('button', { name: 'Verwerfen' }))

    await waitFor(() => expect(onCancel).toHaveBeenCalledTimes(1))
  })

  it('asks again after the user kept editing', async () => {
    const onCancel = renderModal()
    type()
    pressEscape()
    fireEvent.click(await screen.findByRole('button', { name: 'Weiter bearbeiten' }))
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: 'Weiter bearbeiten' })).not.toBeInTheDocument()
    )

    fireEvent.click(screen.getByText('form-cancel'))

    expect(await screen.findByRole('button', { name: 'Verwerfen' })).toBeInTheDocument()
    expect(onCancel).not.toHaveBeenCalled()
  })

  it('does not ask when a changed form is saved', () => {
    const onSuccess = vi.fn()
    const onCancel = renderModal(onSuccess)
    type()

    fireEvent.click(screen.getByText('form-save'))

    expect(onSuccess).toHaveBeenCalled()
    expect(onCancel).not.toHaveBeenCalled()
    expect(screen.queryByText('Änderungen verwerfen?')).not.toBeInTheDocument()
  })
})
