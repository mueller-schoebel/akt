import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { App } from 'antd'
import { CopyLinkButton } from './CopyLinkButton'

const renderButton = (writeText: () => Promise<void>) => {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
  render(
    <App>
      <CopyLinkButton />
    </App>
  )
  fireEvent.click(screen.getByRole('button', { name: 'Link zu dieser Ansicht kopieren' }))
}

describe('CopyLinkButton', () => {
  it('copies the address of the current view', async () => {
    window.history.replaceState({}, '', '/?view=items&items.page=2')
    const writeText = vi.fn().mockResolvedValue(undefined)
    renderButton(writeText)

    expect(await screen.findByText('Link kopiert')).toBeInTheDocument()
    expect(writeText).toHaveBeenCalledWith(window.location.href)
  })

  it('tells the user when copying fails', async () => {
    renderButton(vi.fn().mockRejectedValue(new Error('denied')))

    expect(await screen.findByText(/Der Link konnte nicht kopiert werden/)).toBeInTheDocument()
  })
})
