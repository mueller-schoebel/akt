/**
 * Demo Calendar Clock API service module.
 *
 * Reads/writes the demo org's simulated-date override (HAP-26) that lets a
 * presenter flip the public calendar's open-door count live during a demo.
 */

import apiService from '@shared/services/api/apiService'
import { CALENDAR_CLOCK_ADMIN } from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

/** Wire shape returned by both GET and PUT. */
interface CalendarClockResponse {
  simulated_date: string | null
}

const calendarClockService = {
  /**
   * Get the demo org's current simulated date.
   * @returns {Promise<string | null>} The ISO date override, or `null` if using the real date.
   */
  getSimulatedDate: async (): Promise<string | null> => {
    const response = await apiService.get(CALENDAR_CLOCK_ADMIN)
    return unwrapApiResponse<CalendarClockResponse>(response).simulated_date
  },

  /**
   * Set (or clear) the demo org's simulated date.
   * @param {string | null} simulatedDate - An ISO date (`YYYY-MM-DD`) in December of the current year, or `null` to reset to the real date.
   * @returns {Promise<string | null>} The override now in effect, as confirmed by the backend.
   */
  setSimulatedDate: async (simulatedDate: string | null): Promise<string | null> => {
    const response = await apiService.put(CALENDAR_CLOCK_ADMIN, {
      simulated_date: simulatedDate,
    })
    return unwrapApiResponse<CalendarClockResponse>(response).simulated_date
  },
}

export default calendarClockService
