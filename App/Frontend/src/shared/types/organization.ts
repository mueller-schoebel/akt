/**
 * Organization management types for the Adventskalender Tombola frontend.
 *
 * Types for the Super Admin dashboard's organization list, creation, and
 * soft-delete/restore lifecycle. Unlike most entities in this app,
 * `Organization.id` is a UUID string, not a numeric database id.
 */

/**
 * DSGVO-safe aggregate statistics for a single organization.
 *
 * Computed server-side from the organization's own isolated schema/engine
 * (see `OrganizationStatsService` on the backend) — never includes any
 * customer-identifying data, only counts and sums.
 */
export interface OrganizationStats {
  user_count: number
  /** Distinct prizes (items). */
  item_count: number
  /** Individual prizes (sum of item quantities). */
  prize_units: number
  donor_count: number
  customer_count: number
  total_item_value: number
  years: number[]
}

/**
 * Platform-wide aggregate stats across every active organization (HAP-30).
 *
 * `cross_org_customer_rate` is a fraction (0-1) — multiply by 100 to display
 * as a percentage.
 */
export interface PlatformStats {
  total_customer_accounts: number
  cross_org_customer_rate: number
  active_web_push_subscribers: number
}

/** A single month's draw.started count, oldest first (AT-154). */
export interface UsageStatsDrawsPerMonth {
  month: string
  count: number
}

/**
 * Organization counts per state for the Super-Admin panel (#1099). Demo
 * organizations are counted only in `demo`, never in the other figures.
 */
export interface OrganizationStates {
  /** Non-demo organizations that exist, live or soft-deleted. */
  created: number
  /** Live non-demo organizations with a usage event in the last 12 months. */
  active: number
  /** Non-demo organizations in the 30-day restore window. */
  soft_deleted: number
  /** Demo organizations. */
  demo: number
}

/**
 * Aggregate app-usage stats across every organization for the Super-Admin
 * dashboard (AT-154) — self-hosted product analytics, no personal data.
 * Events of demo organizations are left out (#1099); `draws_per_month`
 * always holds the last 12 calendar months, oldest first.
 */
export interface UsageStats {
  active_organizations: number
  events_by_type: Record<string, number>
  draws_per_month: UsageStatsDrawsPerMonth[]
  organization_states: OrganizationStates
}

/**
 * Represents an organization (tenant) in the tombola system.
 *
 * `deleted_at` is `null` while active; once set, the organization is
 * soft-deleted and eligible for restore for 30 days before a background
 * job hard-deletes it. `stats` is only present on the list endpoint
 * response (`GET /api/admin/organizations`) — absent on create/delete/restore
 * responses, which return the bare organization dict. `is_demo` is `true`
 * for the single, singleton shared demo organization (AT-152) — never set
 * by the Super-Admin create-org flow. `pwa_enabled` (HAP-49) gates whether
 * the customer-facing PWA is reachable for this org — opt-in, off by
 * default, toggled per org by a Super-Admin. `currency` (AT-200) is the
 * ISO 4217 code used to label this org's monetary amounts — always present,
 * defaulting server-side for orgs created before this setting existed.
 * `xlsx_import_override` (list endpoint only, #48) overrides the global
 * Excel-import setting for this org; `null` means the global setting applies.
 */
export interface Organization {
  id: string
  name: string
  slug: string
  created_at: string
  deleted_at: string | null
  is_demo: boolean
  pwa_enabled: boolean
  currency: string
  xlsx_import_override?: boolean | null
  stats?: OrganizationStats
}

/**
 * Form payload used to create a new organization and its initial admin user.
 *
 * Deliberately has no password field — the backend generates a temporary
 * password itself and returns it once in the create response.
 */
export interface OrganizationFormData {
  name: string
  slug: string
  admin_username: string
  admin_email: string
}

/**
 * Response returned by `POST /api/admin/organizations`.
 *
 * `temp_password` is shown to the Super Admin exactly once — it must never
 * be persisted client-side (no localStorage, no re-fetch capability).
 */
export interface OrganizationCreateResponse {
  organization: Organization
  admin: {
    id: number
    username: string
    email: string
    role: string
    is_active: boolean
    created_at: string
  }
  temp_password: string
}

/**
 * An organization's retention settings for customer/donor personal data
 * (AT-208), as returned by `GET /api/organizations/me/retention`.
 *
 * Months count from the end of a person's last season. `null` on the
 * `*_retention_months` fields means "use the platform default"; `0` means
 * "never anonymize". `affected_*` is a read-only preview of how many people
 * the saved values would anonymize right now.
 */
export interface OrganizationRetention {
  customer_retention_months: number | null
  donor_retention_months: number | null
  effective_customer_months: number
  effective_donor_months: number
  default_customer_months: number
  default_donor_months: number
  min_months: number
  max_months: number
  affected_customers: number
  affected_donors: number
  spared_customers_open_prize: number
}

/** The values an org-admin saves; `null` resets a field to the platform default. */
export interface OrganizationRetentionUpdate {
  customer_retention_months: number | null
  donor_retention_months: number | null
}

/** Platform-wide retention defaults (Super Admin), in months; `0` means never. */
export interface RetentionDefaults {
  customer_retention_months: number
  donor_retention_months: number
}

/** A retention period that gets shorter, in months (`old_months` 0 means never). */
export interface ShortenedRetentionPeriod {
  group: 'customers' | 'donors'
  old_months: number
  new_months: number
}

/**
 * Read-only effect of new retention periods. The counts are people due at the
 * next daily run; all are 0 if no period gets shorter.
 */
export interface RetentionPreview {
  /** True if at least one period gets shorter than the one in force. */
  shortened: boolean
  /** The periods that get shorter. */
  periods: ShortenedRetentionPeriod[]
  affected_customers: number
  affected_donors: number
  /** Of the affected people, those not due under the old period. */
  additional_customers: number
  additional_donors: number
  spared_customers_open_prize: number
}

/** {@link RetentionPreview} for the platform defaults, across organizations without an own period. */
export interface RetentionDefaultsPreview extends RetentionPreview {
  affected_organizations: number
  /** Organizations that could not be read and are missing in the counts. */
  unchecked_organizations: number
}
