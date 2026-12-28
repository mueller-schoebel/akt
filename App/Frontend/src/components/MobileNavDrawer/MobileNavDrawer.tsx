import type { ReactNode } from 'react'
import { Drawer, Typography } from 'antd'
import { IdcardOutlined, LogoutOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import YearSelector from '@components/YearSelector'
import * as styles from './MobileNavDrawer.styles'

const { Text } = Typography

/**
 * Item definition for MobileNavDrawer
 */
export interface MobileNavDrawerItem {
  /** Unique identifier for the navigation item */
  key: string
  /** Label/content to display for the item */
  label: ReactNode
}

/**
 * Props for the MobileNavDrawer component
 */
export interface MobileNavDrawerProps {
  /** Whether the drawer is open */
  open: boolean
  /** Callback fired when drawer should close */
  onClose: () => void
  /** Navigation items to display */
  items: MobileNavDrawerItem[]
  /** Key of the currently active navigation item */
  activeKey: string
  /** Callback fired when an item is selected */
  onSelect: (key: string) => void
  /** Optional username to display in the drawer header */
  username?: string
  /** Callback fired when logout is clicked */
  onLogout: () => void
  /** Optional preferences (language, theme) rendered above the logout row */
  preferences?: ReactNode
  /** Opens the own-profile dialog; the row is hidden when omitted */
  onProfile?: () => void
}

/**
 * MobileNavDrawer - Right-side slide-out navigation drawer shown below the
 * md breakpoint (<768px), replacing the desktop Tabs tab-bar.
 * @param props - Component props
 * @param props.open - Whether the drawer is open
 * @param props.onClose - Callback fired when drawer should close
 * @param props.items - Navigation items to display
 * @param props.activeKey - Key of the currently active navigation item
 * @param props.onSelect - Callback fired when an item is selected
 * @param props.username - Optional username to display in the drawer header
 * @param props.onLogout - Callback fired when logout is clicked
 * @param props.preferences - Optional preferences rendered above the logout row
 * @param props.onProfile - Optional callback opening the own-profile dialog
 * @returns The nav drawer markup
 */
export function MobileNavDrawer({
  open,
  onClose,
  items,
  activeKey,
  onSelect,
  username,
  onLogout,
  preferences,
  onProfile,
}: MobileNavDrawerProps) {
  const { t } = useTranslation('shared')

  return (
    <Drawer
      placement="right"
      open={open}
      onClose={onClose}
      closable={false}
      size={280}
      styles={{ body: styles.drawerBody }}
    >
      <div style={styles.header}>
        <div style={styles.brand}>{t('common.app_title')}</div>
        {username && <Text style={styles.username}>{username}</Text>}
      </div>

      <div style={styles.yearRow}>
        <YearSelector showLabel />
      </div>

      <div style={styles.divider} />

      <div role="menu">
        {items.map((item) => {
          const isActive = item.key === activeKey
          return (
            <div
              key={item.key}
              role="menuitem"
              tabIndex={0}
              aria-current={isActive ? 'page' : undefined}
              style={isActive ? styles.navItemActive : styles.navItem}
              onClick={() => {
                onSelect(item.key)
                onClose()
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  onSelect(item.key)
                  onClose()
                }
              }}
            >
              {item.label}
            </div>
          )
        })}
      </div>

      {preferences}

      {onProfile && (
        <div
          role="menuitem"
          tabIndex={0}
          style={styles.navItem}
          onClick={onProfile}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              onProfile()
            }
          }}
        >
          <IdcardOutlined />
          {t('navigation.profile')}
        </div>
      )}

      <div
        role="menuitem"
        tabIndex={0}
        style={styles.footer}
        onClick={onLogout}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            onLogout()
          }
        }}
      >
        <LogoutOutlined />
        {t('navigation.logout')}
      </div>
    </Drawer>
  )
}

export default MobileNavDrawer
