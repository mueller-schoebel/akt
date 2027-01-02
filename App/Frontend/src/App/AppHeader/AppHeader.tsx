import type { ReactNode } from 'react'
import { Grid, Layout } from 'antd'
import { InstallPrompt } from '@shared/components/InstallPrompt'
import { ThemeToggle } from '@shared/components/ThemeToggle'
import { AppHeaderBrand } from '../AppHeaderBrand'
import * as styles from '../App.styles'
import { headerControls } from './AppHeader.styles'

const { Header } = Layout

interface AppHeaderProps {
  /** Narrow-viewport variant: single row, compact brand, no version tag. */
  isMobile: boolean
  /** Right-hand controls (year selector, menus, ...) — the only part that differs per principal. */
  children: ReactNode
}

/**
 * The CI-branded top bar shared by the organisation shell and the SuperAdmin
 * shell (AT-238): brand block on the left; on the right the theme toggle (AT-292, on desktop and
 * mobile) preceded by the install button (AT-286, only when installable), followed by the caller-supplied controls.
 * @param props - Component props.
 * @param props.isMobile - Whether to render the compact mobile variant.
 * @param props.children - Right-hand header controls.
 * @returns The application header.
 */
export function AppHeader({ isMobile, children }: AppHeaderProps) {
  // Below `sm` the title would push the controls, and with them the menu button, off screen.
  const isPhone = Grid.useBreakpoint().sm === false
  return (
    <Header style={isMobile ? styles.headerMobile : styles.header}>
      <AppHeaderBrand showVersion={!isMobile} compact={isMobile} showTitle={!isPhone} />
      <div style={headerControls}>
        <InstallPrompt />
        <ThemeToggle />
        {children}
      </div>
    </Header>
  )
}

export default AppHeader
