export {
  LEGACY_TOKEN_KEY,
  LEGACY_STORAGE_KEYS,
  AUTH_TOKEN_CHANGED_EVENT,
  getAuthSession,
  subscribeAuthSession,
  getSessionGeneration,
  setAuthSession,
  setAuthEmail,
  setRestoring,
  setLogoutFailed,
  clearAuthSession,
  endSessionForToken,
  resetAuthSessionForTests,
} from './authSession'
export type { AuthSessionState } from './authSession'
