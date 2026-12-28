/**
 * Authentication module types
 *
 * Defines types for user authentication, login/register flows, tokens, and auth context management.
 */

/**
 * Represents an authenticated user in the system.
 * Contains user identity, permissions, and account metadata.
 */
export interface User {
  id: number
  username: string
  email: string
  role: 'user' | 'admin' | 'demo'
  is_active: boolean
  created_at: string
  last_login?: string
  organization_id?: string
  /** Whether this user's org is the shared, singleton demo org (AT-152) — hides admin-only affordances there; never relied upon for enforcement. */
  is_demo_org?: boolean
  /** Feature keys individually granted to this user (AT-137/AT-166); the admin bypass is separate (see permission-model.md), and absent/empty both mean no grants. */
  permissions?: string[]
  /** ISO 4217 currency code used to label this org's monetary amounts (AT-200). Always present for a real User; absent only conceptually for a SuperAdminPrincipal. */
  currency?: string
  /** Whether this user's org has the customer PWA enabled (AT-235). Only an explicit `false` locks ticket/QR actions in the admin UI; absent (stale cached session) leaves them available, since the backend enforces the flag regardless. */
  pwa_enabled?: boolean
}

/**
 * Represents an authenticated Super Admin principal.
 *
 * A Super Admin is a platform-level principal — not scoped to any
 * `Organization` — returned by the backend's `SuperAdmin.to_dict()`.
 * Deliberately does NOT have `role`, `is_active`, or `organization_id`:
 * those are org-scoped `User` concepts that have no meaning here.
 *
 * `organization_id` is declared here as `never` (always absent) purely so
 * TypeScript treats this interface as structurally exclusive from `User`
 * (which has `organization_id?: string`) — without it, a `User` value
 * would be structurally assignable to `SuperAdminPrincipal` too (it's a
 * superset of these fields), and `isSuperAdmin`'s negative narrowing
 * (`Principal` minus `SuperAdminPrincipal`) would collapse to `never`
 * instead of `User`. Similarly, `currency` is `never` because a Super
 * Admin has no org, and thus no org-level currency (AT-200), and `pwa_enabled`
 * is `never` for the same reason (an org-level flag, AT-235).
 */
export interface SuperAdminPrincipal {
  id: number
  username: string
  email: string
  created_at: string
  organization_id?: never
  currency?: never
  pwa_enabled?: never
}

/**
 * Any authenticated principal returned by login: an org-scoped `User` or a
 * platform-level `SuperAdminPrincipal`.
 *
 * These two shapes are mutually exclusive, not a hierarchy — a
 * `SuperAdminPrincipal` is never "also" a `User` with extra fields. Use the
 * {@link isSuperAdmin} type guard to discriminate between them rather than
 * casting (`as User`) or checking individual fields ad hoc.
 */
export type Principal = User | SuperAdminPrincipal

/**
 * Type guard distinguishing a `SuperAdminPrincipal` from an org-scoped `User`.
 *
 * Mirrors the backend's own discrimination signal: a SuperAdmin's JWT/login
 * response never carries an `organization_id`, while every `User`'s does.
 * Checking for its absence is the single source of truth for this
 * distinction — prefer this guard over ad hoc `'organization_id' in
 * principal` checks scattered across components.
 * @param principal - The principal to check, or `null` when logged out.
 * @returns `true` if `principal` is a `SuperAdminPrincipal`.
 */
export function isSuperAdmin(principal: Principal | null): principal is SuperAdminPrincipal {
  return principal !== null && !('organization_id' in principal)
}

/** Paginated response structure containing user list and pagination metadata. */
export interface UserListResponse {
  users: User[]
  pagination?: {
    page: number
    per_page: number
    total: number
    pages: number
    has_next: boolean
    has_prev: boolean
  }
}

/**
 * Form payload used to create or edit user accounts.
 */
export interface UserFormData {
  username: string
  email: string
  password?: string
  role?: 'user' | 'admin'
}

/**
 * Login request payload.
 *
 * Credentials required to authenticate an existing user. `org_slug` is optional:
 * when present, the login is scoped to that organization (usernames/emails are only
 * unique per-org); when omitted, the backend attempts a SuperAdmin login instead.
 */
export interface LoginCredentials {
  username: string
  password: string
  org_slug?: string
}

/**
 * User registration request payload.
 *
 * Information required to create a new user account.
 */
export interface RegisterData {
  username: string
  email: string
  password: string
}

/**
 * Authentication token returned after successful login.
 *
 * Only the short-lived JWT access token is part of the JSON body (kept in memory by the
 * client). The refresh token is an HttpOnly cookie the browser handles; JS never sees it.
 */
export interface AuthTokens {
  access_token: string
}

/**
 * Complete authentication response after login/register.
 *
 * Includes tokens, user data, and success message. `user` is a `Principal`
 * rather than a plain `User` because `org_slug`-less logins authenticate a
 * `SuperAdminPrincipal` instead (see {@link LoginCredentials}).
 */
export interface AuthResponse {
  message: string
  access_token: string
  user: Principal
}

/**
 * Response from the unauthenticated "start demo" endpoint (`POST /api/demo/start`).
 *
 * Same token/message shape as {@link AuthResponse}, but `user` is always a
 * plain `User` — never a `SuperAdminPrincipal` — because the demo org's
 * seeded admin is a real, org-scoped user, not a platform-level Super Admin
 * (see {@link Principal}). Additionally carries `demo_expires_at`, the ISO
 * timestamp at which this (shared, singleton) demo org will be
 * auto-deleted; this field only ever appears on this response, never on a
 * regular `AuthResponse`.
 */
export interface DemoStartResponse {
  message: string
  access_token: string
  user: User
  demo_expires_at: string
}

export type { AuthContextType, ProfileUpdateData, ProfileUpdateResponse } from './authContext'
