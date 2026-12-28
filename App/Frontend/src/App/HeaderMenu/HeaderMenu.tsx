/* eslint-disable jsdoc/require-jsdoc -- inline menu item handlers */
import { Button, Dropdown } from 'antd'
import type { MenuProps } from 'antd'
import {
  BulbFilled,
  BulbOutlined,
  GlobalOutlined,
  IdcardOutlined,
  LogoutOutlined,
  MenuOutlined,
  UserOutlined,
} from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useAppContext } from '@shared/context'
import { useLanguage } from '@shared/hooks'
import * as styles from '../App.styles'

interface HeaderMenuProps {
  username?: string
  role?: string
  onLogout: () => void
  /** Opens the own-profile dialog; omitted where self-service is unavailable (super admin, demo org). */
  onProfile?: () => void
}

/**
 * Hamburger dropdown in the app header bundling account info, language, theme and logout.
 * @param props - Component props.
 * @param props.username - Signed-in user's name, shown as the menu's header.
 * @param props.role - Optional role key, shown next to the username.
 * @param props.onLogout - Callback fired when logout is chosen.
 * @param props.onProfile - Optional callback opening the own-profile dialog.
 * @returns The header menu button with its dropdown.
 */
export function HeaderMenu({ username, role, onLogout, onProfile }: HeaderMenuProps) {
  const { t } = useTranslation('shared')
  const { state, actions } = useAppContext()
  const { language, changeLanguage, supportedLanguages } = useLanguage()
  const isLight = state.theme === 'light'

  const items: MenuProps['items'] = [
    {
      key: 'user',
      icon: <UserOutlined />,
      disabled: true,
      label: role ? `${username} · ${t(`users.roles.${role}`)}` : username,
    },
    ...(onProfile
      ? [{ key: 'profile', icon: <IdcardOutlined />, label: t('navigation.profile'), onClick: onProfile }]
      : []),
    { type: 'divider' },
    {
      key: 'language',
      icon: <GlobalOutlined />,
      label: t('navigation.language'),
      children: Object.entries(supportedLanguages).map(([code, name]) => ({
        key: `lang-${code}`,
        label: name,
        extra: code === language.split('-')[0] ? '✓' : undefined,
        onClick: () => changeLanguage(code as keyof typeof supportedLanguages),
      })),
    },
    {
      key: 'theme',
      icon: isLight ? <BulbOutlined /> : <BulbFilled />,
      label: isLight ? t('navigation.theme_toggle_to_dark') : t('navigation.theme_toggle_to_light'),
      onClick: () => actions.setTheme(isLight ? 'dark' : 'light'),
    },
    { type: 'divider' },
    {
      key: 'logout',
      icon: <LogoutOutlined />,
      danger: true,
      label: t('navigation.logout'),
      onClick: onLogout,
    },
  ]

  return (
    <Dropdown menu={{ items }} trigger={['click']} placement="bottomRight">
      <Button
        type="text"
        icon={<MenuOutlined />}
        style={styles.headerMenuButton}
        title={t('navigation.menu')}
        aria-label={t('navigation.menu')}
      />
    </Dropdown>
  )
}

export default HeaderMenu
