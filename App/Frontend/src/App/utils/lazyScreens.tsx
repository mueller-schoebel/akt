import { lazy, Suspense, type ReactNode } from 'react'
import { Spin } from 'antd'
import * as styles from '../App.styles'

// Route-level code splitting (AT-217): these screens (and their heavy
// dependencies, e.g. recharts in DashboardScreen) are only needed once a
// user is authenticated and switches to that specific tab, or — for
// SuperAdminScreen — for the rare SuperAdmin role. Statically importing
// them from the `@screens` barrel bloated the initial bundle to ~1.9MB,
// tanking the Lighthouse performance score for the (unauthenticated)
// landing page. Each is imported from its own module rather than the
// barrel (src/screens/index.ts): importing through the barrel statically
// re-exports every screen, which pulls all of them back into one chunk
// and defeats the code-splitting (Rollup's INEFFECTIVE_DYNAMIC_IMPORT
// warning).
export const CustomerManagementScreen = lazy(() =>
  import('@screens/CustomerManagementScreen').then((m) => ({
    default: m.CustomerManagementScreen,
  }))
)
export const DonatorManagementScreen = lazy(() =>
  import('@screens/DonatorManagementScreen').then((m) => ({
    default: m.DonatorManagementScreen,
  }))
)
export const ItemManagementScreen = lazy(() =>
  import('@screens/ItemManagementScreen').then((m) => ({ default: m.ItemManagementScreen }))
)
export const DrawScreen = lazy(() =>
  import('@screens/DrawScreen').then((m) => ({ default: m.DrawScreen }))
)
export const DashboardScreen = lazy(() =>
  import('@screens/DashboardScreen').then((m) => ({ default: m.DashboardScreen }))
)
export const UserManagementScreen = lazy(() =>
  import('@screens/UserManagementScreen').then((m) => ({ default: m.UserManagementScreen }))
)
export const DemoCalendarClockScreen = lazy(() =>
  import('@screens/DemoCalendarClockScreen').then((m) => ({
    default: m.DemoCalendarClockScreen,
  }))
)
export const SuperAdminScreen = lazy(() =>
  import('@screens/SuperAdminScreen').then((m) => ({ default: m.SuperAdminScreen }))
)
export const OrganizationSettingsScreen = lazy(() =>
  import('@screens/OrganizationSettingsScreen').then((m) => ({
    default: m.OrganizationSettingsScreen,
  }))
)

const tabScreenFallback = (
  <div style={styles.homeTabContent}>
    <Spin size="large" />
  </div>
)

/**
 * Wraps a lazy-loaded screen element in a Suspense boundary with a shared loading fallback.
 * @param screen - The lazy screen element to wrap.
 * @returns The screen wrapped in a Suspense boundary.
 */
export const withScreenSuspense = (screen: ReactNode) => (
  <Suspense fallback={tabScreenFallback}>{screen}</Suspense>
)
