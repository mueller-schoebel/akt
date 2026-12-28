import { Button, Dropdown, type MenuProps } from 'antd'
import { DesktopOutlined, MoonOutlined, SunOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useThemeMode } from '@shared/context/ThemeContext/useThemeMode'
import { THEME_MODES, isThemeMode, type ThemeMode } from '@shared/context/ThemeContext/themeMode'
import { theme } from '@shared/styles'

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

  return (
    <Dropdown
      trigger={['click']}
      menu={{
        items,
        selectable: true,
        selectedKeys: [mode],
        /**
         * Applies the chosen mode.
         * @param info - Ant Design menu click info.
         * @param info.key - Selected menu key (a theme mode).
         */
        onClick: ({ key }) => {
          if (isThemeMode(key)) setMode(key)
        },
      }}
    >
      <Button
        type="text"
        icon={ICONS[mode]}
        style={{ color: theme.colors.textOnDark }}
        title={t('theme.label')}
        aria-label={t('theme.label')}
      />
    </Dropdown>
  )
}
