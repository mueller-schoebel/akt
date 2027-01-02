import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { ThemeProvider } from '@shared/context/ThemeContext'
import { THEME_STORAGE_KEY } from '@shared/context/ThemeContext/themeMode'
import { ThemeToggle } from './ThemeToggle'

beforeEach(() => window.localStorage.clear())

const open = async () => {
  render(
    <ThemeProvider>
      <ThemeToggle />
    </ThemeProvider>
  )
  await userEvent.click(screen.getByRole('button', { name: 'Farbschema' }))
}

describe('ThemeToggle (AT-292)', () => {
  it('offers Light / Dark / System with the current mode selected', async () => {
    await open()
    expect(await screen.findByRole('menuitem', { name: /Hell/ })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: /Dunkel/ })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: /System/ })).toHaveClass(
      'ant-dropdown-menu-item-selected'
    )
  })

  it('switches to dark, persists it and sets data-theme', async () => {
    await open()
    await userEvent.click(await screen.findByRole('menuitem', { name: /Dunkel/ }))
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })

  it('keeps the keyboard focus on the button when the menu has loaded', async () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>
    )
    screen.getByRole('button', { name: 'Farbschema' }).focus()
    await userEvent.keyboard('{Enter}')
    expect(await screen.findByRole('menuitem', { name: /Hell/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Farbschema' })).toHaveFocus()
  })
})
