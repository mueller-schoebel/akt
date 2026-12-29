import { Routes, Route } from 'react-router-dom'
import { PublicCalendarScreen } from './screens/PublicCalendarScreen'
import { RegisterScreen } from './screens/RegisterScreen'
import { LoginScreen } from './screens/LoginScreen'
import { ClaimScreen } from './screens/ClaimScreen'
import { ClaimScanScreen } from './screens/ClaimScanScreen'
import { MyPrizesScreen } from './screens/MyPrizesScreen'
import { KontoScreen } from './screens/KontoScreen'
import { LandingScreen } from './screens/LandingScreen'
import { LegalScreen } from './screens/LegalScreen'
import { AccountDeletedNotice, AppHeader, BottomNav } from './components'

/**
 * Root component for the customer PWA — routes every org-scoped screen
 * under `/kunde/:orgSlug`. `PublicCalendarScreen` still reads its own
 * `orgSlug` from `window.location.pathname` (unchanged since HAP-20); the
 * newer Account Mode screens use `useParams` since they need additional
 * route params (`secret`) that a bare path regex can't cleanly express.
 *
 * `/login` and `/register` are also reachable without an `orgSlug` — the
 * same `LoginScreen`/`RegisterScreen` components render either way (see
 * their docstrings) — so a visitor who lands on `LandingScreen` (the
 * catch-all below) can still sign in without already having an org link.
 * @returns The app's routed markup.
 */
function App() {
  return (
    <>
      <AppHeader />
      <AccountDeletedNotice />
      <Routes>
        <Route path="/kunde/:orgSlug" element={<PublicCalendarScreen />} />
        <Route path="/kunde/:orgSlug/register" element={<RegisterScreen />} />
        <Route path="/kunde/:orgSlug/login" element={<LoginScreen />} />
        <Route path="/kunde/:orgSlug/claim" element={<ClaimScanScreen />} />
        <Route path="/kunde/:orgSlug/claim/:secret" element={<ClaimScreen />} />
        <Route path="/kunde/:orgSlug/meine-preise" element={<MyPrizesScreen />} />
        <Route path="/kunde/:orgSlug/konto" element={<KontoScreen />} />
        <Route path="/register" element={<RegisterScreen />} />
        <Route path="/login" element={<LoginScreen />} />
        <Route path="/impressum" element={<LegalScreen document="impressum" />} />
        <Route path="/datenschutz" element={<LegalScreen document="datenschutz" />} />
        <Route path="*" element={<LandingScreen />} />
      </Routes>
      <BottomNav />
    </>
  )
}

export default App
