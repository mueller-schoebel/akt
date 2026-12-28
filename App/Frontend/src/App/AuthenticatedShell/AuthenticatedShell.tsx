import { Suspense, useEffect, useState } from 'react'
import { App, Layout, Spin, Button, Space, theme, Tabs } from 'antd'
import { MenuOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { YearProvider } from '@shared/context'
import { useAuth, useIsMobile, usePageViewTracking } from '@shared/hooks'
import { isSuperAdmin } from '@shared/types/auth'
import { theme as designTheme } from '@shared/styles'
import { eventBus, EVENTS } from '@shared/utils'
// Per-module imports, not the `../../components` barrel: the barrel re-exports every
// screen's components and would pull them all into one chunk.
import { LegalFooter } from '../../components/LegalFooter'
import YearSelector from '../../components/YearSelector'
import { MobileNavDrawer } from '../../components/MobileNavDrawer'
import { ProfileModal } from '../../components/ProfileModal'
import { DemoBanner } from '../DemoBanner'
import { HeaderMenu } from '../HeaderMenu'
import { DrawerPreferences } from '../DrawerPreferences'
import { AppHeader } from '../AppHeader'
import { getTabItems } from '../utils/tabItems'
import { SuperAdminScreen } from '../utils/lazyScreens'
import * as styles from '../App.styles'

const { Content } = Layout

/**
 * The application shell for an authenticated principal: header, navigation tabs
 * (or the SuperAdmin shell), demo banner and footer. Split out of `MainContent`
 * and loaded lazily so the login page doesn't download post-login code.
 * @returns The authenticated layout.
 */
export function AuthenticatedShell() {
  const { t } = useTranslation('shared')
  const { user, logout, demoExpiresAt } = useAuth()
  // Hook-based modal (not the static `Modal.confirm`) so the dialog gets the active theme (#866).
  const { modal } = App.useApp()
  const { isMobile } = useIsMobile()
  const [activeTab, setActiveTab] = useState('home')
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const isDemoOrg = !!user && !isSuperAdmin(user) && !!user.is_demo_org
  usePageViewTracking(isSuperAdmin(user) ? 'super-admin' : activeTab, isDemoOrg)
  // Own-profile self-service (#954): not for the super admin (the endpoint rejects them) and
  // not in the shared demo org, where a password change would sign out every demo visitor.
  const openProfile = isDemoOrg ? undefined : () => setProfileOpen(true)

  // The dashboard's pending-requests card (HAP-44) switches to the draw tab.
  useEffect(() => eventBus.on(EVENTS.SHOW_PENDING_CHANGE_REQUESTS, () => setActiveTab('draw')), [])

  // Close the drawer once the viewport is no longer mobile.
  useEffect(() => {
    if (!isMobile) setDrawerOpen(false)
  }, [isMobile])
  const {
    token: { colorBgContainer, borderRadiusLG },
  } = theme.useToken()

  /** Show logout confirmation modal */
  const handleLogoutClick = (): void => {
    modal.confirm({
      title: t('navigation.logout'),
      content: t('common.confirm_logout'),
      okText: t('common.yes'),
      cancelText: t('common.no'),
      okButtonProps: { danger: true },
      onOk() {
        logout()
      },
    })
  }

  // A SuperAdmin is not scoped to any Organization, so it gets a genuinely
  // separate shell rather than a tab in the org-scoped layout below: no
  // YearProvider/YearSelector (year-based tenancy is per-org) and no
  // tabItems (all org-scoped entities like Items/Customers/Draw).
  if (isSuperAdmin(user)) {
    return (
      <Layout style={styles.mainLayout}>
        <AppHeader isMobile={isMobile}>
          <HeaderMenu username={user.username} onLogout={handleLogoutClick} />
        </AppHeader>

        <Content style={{ padding: `${designTheme.spacing.md}px` }}>
          <div style={styles.contentWrapper(colorBgContainer, borderRadiusLG, isMobile)}>
            <Suspense
              fallback={
                <div style={styles.loadingContainer}>
                  <Spin size="large" />
                </div>
              }
            >
              <SuperAdminScreen />
            </Suspense>
          </div>
        </Content>
        <LegalFooter />
      </Layout>
    )
  }

  return (
    <YearProvider>
      <Layout style={styles.mainLayout}>
        <AppHeader isMobile={isMobile}>
          <Space size="large">
            {isMobile ? (
              <Button
                type="text"
                icon={<MenuOutlined />}
                onClick={() => setDrawerOpen(true)}
                style={styles.headerMenuButton}
                title={t('navigation.menu')}
                aria-label={t('navigation.menu')}
              />
            ) : (
              <>
                <YearSelector />
                <HeaderMenu
                  username={user?.username}
                  role={user?.role}
                  onLogout={handleLogoutClick}
                  onProfile={openProfile}
                />
              </>
            )}
          </Space>
        </AppHeader>

        <MobileNavDrawer
          open={drawerOpen}
          onClose={() => setDrawerOpen(false)}
          items={getTabItems(t, user?.role, user?.is_demo_org, user?.permissions)}
          activeKey={activeTab}
          onSelect={setActiveTab}
          username={user?.username}
          preferences={<DrawerPreferences />}
          onProfile={
            openProfile &&
            (() => {
              setDrawerOpen(false)
              openProfile()
            })
          }
          onLogout={() => {
            setDrawerOpen(false)
            handleLogoutClick()
          }}
        />

        {demoExpiresAt && <DemoBanner expiresAt={demoExpiresAt} />}

        <ProfileModal open={profileOpen} onClose={() => setProfileOpen(false)} />

        <Content style={{ padding: `${designTheme.spacing.md}px` }}>
          <div style={styles.contentWrapper(colorBgContainer, borderRadiusLG, isMobile)}>
            <Tabs
              activeKey={activeTab}
              onChange={setActiveTab}
              size="large"
              tabBarStyle={isMobile ? { display: 'none' } : undefined}
              items={getTabItems(t, user?.role, user?.is_demo_org, user?.permissions)}
            />
          </div>
        </Content>
        <LegalFooter />
      </Layout>
    </YearProvider>
  )
}

export default AuthenticatedShell
