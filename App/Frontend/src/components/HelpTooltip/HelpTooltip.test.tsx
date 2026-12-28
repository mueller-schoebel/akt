import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Button } from 'antd'
import { EditOutlined } from '@ant-design/icons'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { HelpTooltip } from './HelpTooltip'

const originalMatchMedia = window.matchMedia

/**
 * Mocks `matchMedia` so `(pointer: coarse)` reports the given value.
 * @param coarse - Whether the primary pointer is coarse (touch).
 */
function mockPointer(coarse: boolean) {
  window.matchMedia = vi.fn((query: string) => ({
    matches: query === '(pointer: coarse)' ? coarse : false,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
  })) as unknown as typeof window.matchMedia
}

/**
 * Renders a HelpTooltip inside the i18n provider.
 * @param ui - Element under test.
 * @returns Render result.
 */
function renderHelp(ui: React.ReactElement) {
  return render(<I18nextProvider i18n={i18n}>{ui}</I18nextProvider>)
}

describe('HelpTooltip', () => {
  afterEach(() => {
    window.matchMedia = originalMatchMedia
  })

  describe('wrapping an icon-only action (desktop)', () => {
    it('shows the translated help text on hover', async () => {
      mockPointer(false)
      renderHelp(
        <HelpTooltip helpKey="help.entityList.edit">
          <Button type="text" icon={<EditOutlined />} />
        </HelpTooltip>
      )
      await userEvent.hover(screen.getByRole('button'))
      expect(await screen.findByRole('tooltip')).toHaveTextContent('Bearbeiten')
    })

    it('shows the help text on keyboard focus', async () => {
      mockPointer(false)
      renderHelp(
        <HelpTooltip helpKey="help.entityList.edit">
          <Button type="text" icon={<EditOutlined />} />
        </HelpTooltip>
      )
      await userEvent.tab()
      expect(screen.getByRole('button')).toHaveFocus()
      expect(await screen.findByRole('tooltip')).toHaveTextContent('Bearbeiten')
    })

    it('closes on Escape without moving focus', async () => {
      mockPointer(false)
      renderHelp(
        <HelpTooltip helpKey="help.entityList.edit">
          <Button type="text" icon={<EditOutlined />} />
        </HelpTooltip>
      )
      await userEvent.tab()
      await screen.findByRole('tooltip')
      await userEvent.keyboard('{Escape}')
      await waitFor(() => expect(screen.getByRole('tooltip', { hidden: true })).not.toBeVisible())
      expect(screen.getByRole('button')).toHaveFocus()
    })

    it('labels an unlabelled child for screen readers but keeps an existing aria-label', () => {
      mockPointer(false)
      renderHelp(
        <>
          <HelpTooltip text="Neu laden">
            <Button type="text" icon={<EditOutlined />} />
          </HelpTooltip>
          <HelpTooltip text="Ignoriert">
            <Button type="text" icon={<EditOutlined />} aria-label="Eigenes Label" />
          </HelpTooltip>
        </>
      )
      expect(screen.getByRole('button', { name: 'Neu laden' })).toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'Eigenes Label' })).toBeInTheDocument()
    })

    it('does not hijack the click of the wrapped action', () => {
      mockPointer(false)
      const onClick = vi.fn()
      renderHelp(
        <HelpTooltip helpKey="help.entityList.edit">
          <Button type="text" icon={<EditOutlined />} onClick={onClick} />
        </HelpTooltip>
      )
      fireEvent.click(screen.getByRole('button'))
      expect(onClick).toHaveBeenCalledTimes(1)
    })
  })

  describe('wrapping an icon-only action (touch)', () => {
    it('leaves the action untouched: tap runs the action, no tooltip, still labelled', async () => {
      mockPointer(true)
      const onClick = vi.fn()
      renderHelp(
        <HelpTooltip helpKey="help.entityList.edit">
          <Button type="text" icon={<EditOutlined />} onClick={onClick} />
        </HelpTooltip>
      )
      await userEvent.click(screen.getByRole('button', { name: 'Bearbeiten' }))
      expect(onClick).toHaveBeenCalledTimes(1)
      expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()
    })
  })

  describe('standalone info icon', () => {
    it('desktop: shows the tooltip on hover and focus', async () => {
      mockPointer(false)
      renderHelp(<HelpTooltip helpKey="help.entityList.delete" />)
      const trigger = screen.getByRole('button', { name: 'Hilfe' })
      await userEvent.hover(trigger)
      expect(await screen.findByRole('tooltip')).toHaveTextContent('Löschen')
      await userEvent.unhover(trigger)
      await waitFor(() => expect(screen.getByRole('tooltip', { hidden: true })).not.toBeVisible())
      await userEvent.tab()
      expect(trigger).toHaveFocus()
      // AT-330: the tooltip node from the hover above stays mounted (hidden), so
      // findByRole resolves to it before the focus-triggered re-open has
      // finished; retry the visibility assertion itself instead.
      await waitFor(() => expect(screen.getByRole('tooltip', { hidden: true })).toBeVisible())
    })

    it('desktop: closes on Escape', async () => {
      mockPointer(false)
      renderHelp(<HelpTooltip helpKey="help.entityList.delete" />)
      await userEvent.tab()
      await screen.findByRole('tooltip')
      await userEvent.keyboard('{Escape}')
      await waitFor(() => expect(screen.getByRole('tooltip', { hidden: true })).not.toBeVisible())
    })

    it('touch: opens a popover on tap and closes on Escape', async () => {
      mockPointer(true)
      renderHelp(<HelpTooltip helpKey="help.entityList.delete" />)
      expect(screen.queryByText('Löschen', { selector: '.ant-popover *' })).not.toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Hilfe' }))
      const popover = await screen.findByRole('tooltip')
      expect(popover).toHaveTextContent('Löschen')
      expect(popover.closest('.ant-popover')).not.toBeNull()
      await userEvent.keyboard('{Escape}')
      await waitFor(() => expect(screen.getByRole('tooltip', { hidden: true })).not.toBeVisible())
    })

    it('does not show a hover tooltip on touch devices', async () => {
      mockPointer(true)
      renderHelp(<HelpTooltip helpKey="help.entityList.delete" />)
      await userEvent.hover(screen.getByRole('button', { name: 'Hilfe' }))
      expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()
    })

    it('exposes the text to screen readers via aria-describedby', () => {
      mockPointer(false)
      renderHelp(<HelpTooltip helpKey="help.entityList.delete" />)
      const trigger = screen.getByRole('button', { name: 'Hilfe' })
      const describedBy = trigger.getAttribute('aria-describedby')
      expect(describedBy).toBeTruthy()
      expect(document.getElementById(describedBy!)).toHaveTextContent('Löschen')
    })

    it('renders English text when the language is switched', async () => {
      mockPointer(false)
      await i18n.changeLanguage('en')
      try {
        renderHelp(<HelpTooltip helpKey="help.entityList.delete" />)
        const trigger = screen.getByRole('button', { name: 'Help' })
        expect(
          document.getElementById(trigger.getAttribute('aria-describedby')!)
        ).toHaveTextContent('Delete')
      } finally {
        await i18n.changeLanguage('de')
      }
    })
  })
})
