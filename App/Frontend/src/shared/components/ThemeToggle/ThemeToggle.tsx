import { useLayoutEffect, useRef, useState } from 'react'
import { Button, type MenuProps } from 'antd'
import { DesktopOutlined, MoonOutlined, SunOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useThemeMode } from '@shared/context/ThemeContext/useThemeMode'
import { THEME_MODES, isThemeMode, type ThemeMode } from '@shared/context/ThemeContext/themeMode'
import { theme } from '@shared/styles'
import type { ThemeMenuProps } from './components/ThemeMenu'

/**
 * Loads the menu module; the browser fetches it once.
 * @returns The module.
 */
const loadThemeMenu = () => import('./components/ThemeMenu')

/**
 * Fetches the menu ahead of the click; a failure is handled by the click itself.
 * @returns Nothing.
 */
const preloadThemeMenu = () => void loadThemeMenu().catch(() => {})

const ICONS: Record<ThemeMode, React.ReactNode> = {
  light: <SunOutlined />,
  dark: <MoonOutlined />,
  system: <DesktopOutlined />,
}

/**
 * Header control to choose the colour theme (Hell / Dunkel / System, AT-292).
 * Icon-only button showing the current choice, opening a menu of the three
 * modes — compact enough for the mobile header. Sits on the dark header, so
 * its icon uses the on-dark text colour.
 * @returns The theme toggle dropdown.
 */
export function ThemeToggle() {
  const { t } = useTranslation()
  const { mode, setMode } = useThemeMode()

  const labels: Record<ThemeMode, string> = {
    light: t('theme.light'),
    dark: t('theme.dark'),
    system: t('theme.system'),
  }
  const items: MenuProps['items'] = THEME_MODES.map((m) => ({
    key: m,
    icon: ICONS[m],
    label: labels[m],
  }))

  // The menu is loaded on the first use (#64). Only a click swaps it in: swapping on hover or
  // press would replace the button in the middle of the click.
  const [Menu, setMenu] = useState<React.ComponentType<ThemeMenuProps> | null>(null)
  const [open, setOpen] = useState(false)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const refocus = useRef(false)

  // The button is a new element once it sits inside the menu: keep the keyboard focus on it.
  useLayoutEffect(() => {
    if (Menu && refocus.current) buttonRef.current?.focus()
  }, [Menu])

  /** Loads the menu and opens it. */
  const openMenu = () => {
    loadThemeMenu().then(
      (module) => {
        refocus.current = document.activeElement === buttonRef.current
        setMenu(() => module.ThemeMenu)
        setOpen(true)
      },
      () => {}
    )
  }

  const button = (
    <Button
      ref={buttonRef}
      type="text"
      icon={ICONS[mode]}
      style={{ color: theme.colors.textOnDark }}
      title={t('theme.label')}
      aria-label={t('theme.label')}
      onClick={Menu ? undefined : openMenu}
      onPointerEnter={Menu ? undefined : preloadThemeMenu}
      onFocus={Menu ? undefined : preloadThemeMenu}
    />
  )

  if (!Menu) return button

  return (
    <Menu
      items={items}
      selectedKey={mode}
      open={open}
      onOpenChange={setOpen}
      onSelect={(key) => {
        if (isThemeMode(key)) setMode(key)
      }}
    >
      {button}
    </Menu>
  )
}
