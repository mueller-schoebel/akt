/**
 * Donator logo loading hook module.
 *
 * A donator's logo is served by an authenticated endpoint (a plain
 * `<img src>` can't carry the JWT), so this hook fetches it as a Blob and
 * exposes an object URL, revoking it on unmount or when the donator/logo
 * state changes. Fails open (`logoUrl: null`) on a fetch error, since a
 * missing thumbnail shouldn't break the surrounding list/form.
 */

import { useEffect, useState } from 'react'
import donatorService from '@shared/services/donator/donatorService'

interface UseDonatorLogoResult {
  logoUrl: string | null
  isLoading: boolean
}

/**
 * Hook for loading a donator's logo as a displayable object URL.
 * @param donatorId - The donator's ID, or `null` if not yet known (e.g. an unsaved new donator).
 * @param hasLogo - Whether the donator currently has a logo (from `Donator.has_logo`).
 * @param refreshKey - Optional value to force a re-fetch even when `donatorId`/`hasLogo`
 *   don't change value (e.g. replacing an existing logo with a new one, where `hasLogo`
 *   is `true` both before and after). Callers that don't need this can omit it.
 * @returns The logo's object URL (or `null`), and whether the fetch is in flight.
 */
export const useDonatorLogo = (
  donatorId: number | null,
  hasLogo: boolean,
  refreshKey?: number | string
): UseDonatorLogoResult => {
  const [logoUrl, setLogoUrl] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  useEffect(() => {
    if (!donatorId || !hasLogo) {
      setLogoUrl(null)
      return
    }

    let cancelled = false
    let objectUrl: string | null = null
    setIsLoading(true)

    donatorService
      .getDonatorLogoBlob(donatorId)
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setLogoUrl(objectUrl)
      })
      .catch(() => {
        if (!cancelled) setLogoUrl(null)
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [donatorId, hasLogo, refreshKey])

  return { logoUrl, isLoading }
}
