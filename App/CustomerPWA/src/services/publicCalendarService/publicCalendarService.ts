/**
 * Public Calendar API service module.
 *
 * Fetch wrapper for the unauthenticated public-calendar endpoint. Uses the
 * bare `fetch` API rather than mainline's `@shared/services/api/apiService`
 * axios client: `CustomerPWA` is a standalone package with no build-time
 * access to that alias, and this endpoint needs no auth headers at all.
 */

/** One drawn prize, in frontend (camelCase) shape. */
export interface PublicCalendarPrize {
  sponsorName: string
  itemName: string
  winningNumber: number
}

/** One door in the public calendar, in frontend (camelCase) shape. */
export interface PublicCalendarDoor {
  day: number
  locked: boolean
  prizes: PublicCalendarPrize[]
}

/** Wire shape of one prize, as returned by the backend (snake_case). */
interface PublicCalendarPrizeResponse {
  sponsor_name: string
  item_name: string
  winning_number: number
}

/** Wire shape returned by the backend (snake_case). */
interface PublicCalendarDoorResponse {
  day: number
  locked: boolean
  prizes?: PublicCalendarPrizeResponse[]
}

/** Error body shape returned by the backend's global error handlers. */
interface ApiErrorBody {
  error_code?: string
}

/**
 * Thrown when the public calendar endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers can resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class PublicCalendarApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'PublicCalendarApiError'
    this.errorCode = errorCode
    this.status = status
  }
}

export const publicCalendarService = {
  /**
   * Fetch the 24-door public calendar for an organization's current year.
   * @param orgSlug - The organization's public slug (from the `/kunde/<org_slug>` URL).
   * @returns The 24 doors, in day order.
   */
  getCalendar: async (orgSlug: string): Promise<PublicCalendarDoor[]> => {
    const response = await fetch(`/api/public/customer-portal/calendar/${orgSlug}`)

    if (!response.ok) {
      const body = (await response.json().catch(() => ({}))) as ApiErrorBody
      throw new PublicCalendarApiError(
        `Failed to load calendar (HTTP ${response.status})`,
        body.error_code ?? 'unknown',
        response.status
      )
    }

    const doors = (await response.json()) as PublicCalendarDoorResponse[]
    return doors.map((door) => ({
      day: door.day,
      locked: door.locked,
      prizes: (door.prizes ?? []).map((prize) => ({
        sponsorName: prize.sponsor_name,
        itemName: prize.item_name,
        winningNumber: prize.winning_number,
      })),
    }))
  },
}

export default publicCalendarService
