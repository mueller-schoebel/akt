import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { Button, Drawer, Modal } from 'antd'
import { FocusedPopconfirm } from './FocusedPopconfirm'

describe('FocusedPopconfirm', () => {
  // A popup outside the dialog cannot be focused: the dialog's focus trap takes the focus back.
  it.each([
    ['a dialog', Modal],
    ['a drawer', Drawer],
  ])('asks inside %s', async (_, Surrounding) => {
    render(
      <Surrounding open title="around">
        <FocusedPopconfirm title="Remove?" okText="Yes" cancelText="No">
          <Button>remove</Button>
        </FocusedPopconfirm>
      </Surrounding>
    )
    fireEvent.click(screen.getByRole('button', { name: 'remove' }))

    const no = await screen.findByRole('button', { name: 'No' })
    expect(screen.getByRole('dialog')).toContainElement(no)
  })
})
