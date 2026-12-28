import {
  TeamOutlined,
  HomeOutlined,
  GiftOutlined,
  TagsOutlined,
  TrophyOutlined,
  UserOutlined,
  DashboardOutlined,
  ClockCircleOutlined,
  SettingOutlined,
} from '@ant-design/icons'
import type { TFunction } from 'i18next'
import { WhatsNewCard } from '../../components/Tabs/WhatsNewCard'
import * as styles from '../App.styles'
import { Typography } from 'antd'
import { hasFeaturePermission } from '@shared/hooks'
import {
  CustomerManagementScreen,
  DonatorManagementScreen,
  ItemManagementScreen,
  DrawScreen,
  DashboardScreen,
  UserManagementScreen,
  DemoCalendarClockScreen,
  OrganizationSettingsScreen,
  withScreenSuspense,
} from './lazyScreens'

const { Title, Text } = Typography

/**
 * Generates the tabs configuration items array for the main application navigation.
 * @param t - i18next translation function.
 * @param userRole - Current user's role.
 * @param isDemoOrg - Whether the current session is the shared demo org
 *   (AT-152) — user management is hidden there entirely (server-enforced
 *   too, see UserService.reject_if_demo_org), since letting any anonymous
 *   visitor create/edit/delete users in a shared sandbox would let them
 *   lock out or spam the one seeded account everyone uses.
 * @param permissions - The current user's granted feature list (AT-166).
 *   Tabs whose feature isn't in this list are hidden for non-admins — see
 *   `hasFeaturePermission`.
 * @returns Array of Tab items.
 */
export const getTabItems = (
  t: TFunction,
  userRole?: string,
  isDemoOrg?: boolean,
  permissions?: string[]
) => [
  {
    key: 'home',
    label: (
      <span>
        <HomeOutlined />
        {t('common.home', 'Home')}
      </span>
    ),
    children: (
      <>
        <div style={styles.homeTabContent}>
          <Title level={4}>{t('home.welcome_back')}</Title>
          <Text type="secondary" style={styles.homeTabDescription}>
            {t('home.subtitle')}
          </Text>
          <ul style={styles.featuresList}>
            <li>{t('home.features.customers')}</li>
            <li>{t('home.features.donors')}</li>
            <li>{t('home.features.items')}</li>
            <li>{t('home.features.winning_numbers')}</li>
            <li>{t('home.features.auth')}</li>
            <li>{t('home.features.ui')}</li>
          </ul>
          <WhatsNewCard />
        </div>
      </>
    ),
  },
  ...(hasFeaturePermission('customers', userRole, permissions)
    ? [
        {
          key: 'customers',
          label: (
            <span>
              <TeamOutlined />
              {t('navigation.customers')}
            </span>
          ),
          children: withScreenSuspense(<CustomerManagementScreen />),
        },
      ]
    : []),
  ...(hasFeaturePermission('donors', userRole, permissions)
    ? [
        {
          key: 'donators',
          label: (
            <span>
              <GiftOutlined />
              {t('navigation.donors')}
            </span>
          ),
          children: withScreenSuspense(<DonatorManagementScreen />),
        },
      ]
    : []),
  ...(hasFeaturePermission('items', userRole, permissions)
    ? [
        {
          key: 'items',
          label: (
            <span>
              <TagsOutlined />
              {t('navigation.items')}
            </span>
          ),
          children: withScreenSuspense(<ItemManagementScreen />),
        },
      ]
    : []),
  ...(hasFeaturePermission('draws', userRole, permissions)
    ? [
        {
          key: 'draw',
          label: (
            <span>
              <TrophyOutlined />
              {t('navigation.draw')}
            </span>
          ),
          children: withScreenSuspense(<DrawScreen />),
        },
      ]
    : []),
  ...(userRole === 'admin'
    ? [
        {
          key: 'dashboard',
          label: (
            <span>
              <DashboardOutlined />
              {t('navigation.dashboard', 'Dashboard')}
            </span>
          ),
          children: withScreenSuspense(<DashboardScreen />),
        },
      ]
    : []),
  ...((userRole === 'admin' || userRole === 'demo') && isDemoOrg
    ? [
        {
          key: 'demo-calendar-clock',
          label: (
            <span>
              <ClockCircleOutlined />
              {t('navigation.demo_calendar_clock', 'Demo-Uhr')}
            </span>
          ),
          children: withScreenSuspense(<DemoCalendarClockScreen />),
        },
      ]
    : []),
  ...(userRole === 'admin' && !isDemoOrg
    ? [
        {
          key: 'users',
          label: (
            <span>
              <UserOutlined />
              {t('navigation.users', 'Benutzer')}
            </span>
          ),
          children: withScreenSuspense(<UserManagementScreen />),
        },
      ]
    : []),
  ...(userRole === 'admin'
    ? [
        {
          key: 'settings',
          label: (
            <span>
              <SettingOutlined />
              {t('navigation.settings', 'Einstellungen')}
            </span>
          ),
          children: <OrganizationSettingsScreen />,
        },
      ]
    : []),
]
