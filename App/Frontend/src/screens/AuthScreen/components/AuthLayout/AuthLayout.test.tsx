import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { ThemeProvider } from '@shared/context/ThemeContext'
import { THEME_STORAGE_KEY } from '@shared/context/ThemeContext/themeMode'
import { AuthLayout } from './AuthLayout'

beforeEach(() => window.localStorage.clear())

const renderLayout = () =>
  render(
    <ThemeProvider>
      <AuthLayout>
        <form aria-label="login-form" />
      </AuthLayout>
    </ThemeProvider>
  )

describe('AuthLayout theme toggle (AT-293)', () => {
  it('renders the form content next to the theme toggle', () => {
    renderLayout()
    expect(screen.getByRole('form', { name: 'login-form' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Farbschema' })).toBeInTheDocument()
  })

  it('lets the user pick dark mode before logging in', async () => {
    renderLayout()
    await userEvent.click(screen.getByRole('button', { name: 'Farbschema' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: /Dunkel/ }))
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })
})
