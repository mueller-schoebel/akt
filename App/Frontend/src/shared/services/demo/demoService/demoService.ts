import apiService from '@shared/services/api/apiService'
import { DEMO_START, DEMO_STATUS } from '@shared/constants/api'
import type { DemoStartResponse } from '@shared/types/auth'
import { unwrapApiResponse } from '@shared/utils'

export const demoService = {
  /**
   * Start (or join) the shared demo organization.
   *
   * Calls the unauthenticated `POST /api/demo/start` endpoint: it either
   * creates a fresh, seeded demo org or reuses the currently active one (at
   * most one exists at a time — every visitor during its lifetime shares
   * the same org) and mints login tokens for its seeded admin user directly,
   * no credentials required.
   * @returns Promise resolving to tokens, user, and the demo org's expiry timestamp.
   */
  start: async (): Promise<DemoStartResponse> => {
    const response = await apiService.post(DEMO_START, {})
    return unwrapApiResponse<DemoStartResponse>(response)
  },

  /**
   * Check whether the demo feature is currently enabled.
   *
   * Calls the unauthenticated `GET /api/demo/status` endpoint — used by
   * the login screen to decide whether to show the "Demo ausprobieren"
   * button at all, before any user is authenticated. The backend
   * enforces the same toggle again inside `POST /api/demo/start` itself
   * (defense in depth); this call is only for the UI decision, never
   * relied upon for security.
   * @returns Promise resolving to whether the demo feature is enabled.
   */
  getStatus: async (): Promise<boolean> => {
    const response = await apiService.get(DEMO_STATUS)
    return unwrapApiResponse<{ enabled: boolean }>(response).enabled
  },
}

export default demoService
