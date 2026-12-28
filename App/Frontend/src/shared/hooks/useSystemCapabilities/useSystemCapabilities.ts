/**
 * System capabilities hook module.
 *
 * Fetches what the app can currently do. Unknown (loading or failed) is
 * treated as "available": the backend stays authoritative and rejects an
 * unscannable upload fail-closed, so a UI-side fetch failure must never
 * lock users out of a working feature.
 */

import { useEffect, useState } from 'react'
import { systemHealthService } from '@shared/services/systemHealth/systemHealthService'

interface UseSystemCapabilitiesResult {
  logoUploadAvailable: boolean
}

/**
 * Hook exposing the current system capabilities.
 * @returns Capability flags; `logoUploadAvailable` is `false` only when the backend says so.
 */
export const useSystemCapabilities = (): UseSystemCapabilitiesResult => {
  const [logoUploadAvailable, setLogoUploadAvailable] = useState(true)

  useEffect(() => {
    let cancelled = false
    systemHealthService
      .getCapabilities()
      .then((capabilities) => {
        if (!cancelled) setLogoUploadAvailable(capabilities.logo_upload)
      })
      .catch(() => {
        // Fail open on the UI side; the backend rejects unscannable uploads.
      })
    return () => {
      cancelled = true
    }
  }, [])

  return { logoUploadAvailable }
}
