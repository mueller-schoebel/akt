import { describe, it, expect, vi, beforeAll } from 'vitest'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import userEvent from '@testing-library/user-event'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { YearProvider } from '@shared/context'
import { MobileNavDrawer } from './MobileNavDrawer'

const items = [
  { key: 'home', label: <span>Home</span> },
  { key: 'customers', label: <span>Customers</span> },
]

/**
 * Test wrapper providing the i18n, Ant Design App, and year context
 * MobileNavDrawer needs for translations and YearSelector support.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>
        <YearProvider>{children}</YearProvider>
      </App>
    </I18nextProvider>
  )
}

describe('MobileNavDrawer', () => {
  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  })

  it('renders every item and highlights the active one', () => {
    render(
      <TestWrapper>
        <MobileNavDrawer
          open
          onClose={vi.fn()}
          items={items}
          activeKey="customers"
          onSelect={vi.fn()}
          username="demo-admin"
          onLogout={vi.fn()}
        />
      </TestWrapper>
    )
    expect(screen.getByText('Home')).toBeInTheDocument()
    expect(screen.getByText('Customers')).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'Customers' })).toHaveAttribute(
      'aria-current',
      'page'
    )
    expect(screen.getByRole('menuitem', { name: 'Home' })).not.toHaveAttribute('aria-current')
  })

  it('calls onSelect and onClose when an item is clicked', async () => {
    const onSelect = vi.fn()
    const onClose = vi.fn()
    render(
      <TestWrapper>
        <MobileNavDrawer
          open
          onClose={onClose}
          items={items}
          activeKey="home"
          onSelect={onSelect}
          username="demo-admin"
          onLogout={vi.fn()}
        />
      </TestWrapper>
    )
    await userEvent.click(screen.getByRole('menuitem', { name: 'Customers' }))
    expect(onSelect).toHaveBeenCalledWith('customers')
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('calls onLogout when the logout item is clicked', async () => {
    const onLogout = vi.fn()
    render(
      <TestWrapper>
        <MobileNavDrawer
          open
          onClose={vi.fn()}
          items={items}
          activeKey="home"
          onSelect={vi.fn()}
          username="demo-admin"
          onLogout={onLogout}
        />
      </TestWrapper>
    )
    await userEvent.click(screen.getByRole('menuitem', { name: /log out|abmelden/i }))
    expect(onLogout).toHaveBeenCalledTimes(1)
  })

  it('shows the username', () => {
    render(
      <TestWrapper>
        <MobileNavDrawer
          open
          onClose={vi.fn()}
          items={items}
          activeKey="home"
          onSelect={vi.fn()}
          username="demo-admin"
          onLogout={vi.fn()}
        />
      </TestWrapper>
    )
    expect(screen.getByText('demo-admin')).toBeInTheDocument()
  })

  it('offers the profile row only when onProfile is given', async () => {
    const onProfile = vi.fn()
    const { rerender } = render(
      <TestWrapper>
        <MobileNavDrawer open onClose={vi.fn()} items={items} activeKey="home" onSelect={vi.fn()} onLogout={vi.fn()} />
      </TestWrapper>
    )
    expect(screen.queryByRole('menuitem', { name: /Mein Profil/ })).not.toBeInTheDocument()

    rerender(
      <TestWrapper>
        <MobileNavDrawer
          open
          onClose={vi.fn()}
          items={items}
          activeKey="home"
          onSelect={vi.fn()}
          onLogout={vi.fn()}
          onProfile={onProfile}
        />
      </TestWrapper>
    )
    await userEvent.click(screen.getByRole('menuitem', { name: /Mein Profil/ }))
    expect(onProfile).toHaveBeenCalledTimes(1)
  })
})
