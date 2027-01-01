export const AUTH_LOGIN = '/api/auth/login' as const
export const AUTH_REFRESH = '/api/auth/refresh' as const
export const AUTH_LOGOUT = '/api/auth/logout' as const
export const AUTH_PROFILE = '/api/auth/profile' as const
export const AUTH_PROFILE_UPDATE = '/api/auth/profile' as const
export const AUTH_REGISTER = '/api/auth/register' as const
// Organization self-service (for org-admin, not super-admin)
export const ORGANIZATION_CURRENCY = '/api/organizations/me/currency' as const
export const ORGANIZATION_RETENTION = '/api/organizations/me/retention' as const
export const ORGANIZATION_RETENTION_PREVIEW = `${ORGANIZATION_RETENTION}/preview` as const
export const DEMO_START = '/api/demo/start' as const
export const DEMO_STATUS = '/api/demo/status' as const
export const DASHBOARD_STATS = function (year?: number) {
  return year ? (`/api/dashboard/stats?year=${year}` as const) : ('/api/dashboard/stats' as const)
}
export const DASHBOARD_PROGRESS = function (year: number) {
  return `/api/dashboard/progress?year=${year}` as const
}
export const DASHBOARD_DELIVERY_BY_DAY = function (year: number) {
  return `/api/dashboard/delivery-by-day?year=${year}` as const
}
export const CALENDAR_CLOCK_ADMIN = '/api/admin/customer-portal/calendar-clock' as const

export const YEAR_METADATA_RETRIEVE = function (year: number) {
  return `/api/years/${year}/metadata` as const
}
export const YEAR_METADATA_CREATE = function (year: number) {
  return `/api/years/${year}/metadata` as const
}
export const YEAR_METADATA_UPDATE = function (year: number) {
  return `/api/years/${year}/metadata` as const
}
export const YEAR_METADATA_DELETE = function (year: number) {
  return `/api/years/${year}/metadata` as const
}

export const CUSTOMERS_LIST = '/api/customers' as const
export const CUSTOMERS_CREATE = '/api/customers' as const
export const CUSTOMERS_RETRIEVE = function (id: string | number) {
  return `/api/customers/${id}` as const
}
export const CUSTOMERS_UPDATE = function (id: string | number) {
  return `/api/customers/${id}` as const
}
export const CUSTOMERS_DELETE = function (id: string | number) {
  return `/api/customers/${id}` as const
}
export const CUSTOMERS_ACCEPT_CONTACT_CHANGE = function (id: string | number) {
  return `/api/customers/${id}/accept-contact-change` as const
}
export const CUSTOMERS_REJECT_CONTACT_CHANGE = function (id: string | number) {
  return `/api/customers/${id}/reject-contact-change` as const
}
export const CUSTOMERS_WINNING_NUMBERS = function (customerId: string | number) {
  return `/api/customers/${customerId}/winning-numbers` as const
}
export const CUSTOMERS_WINNING_NUMBERS_CREATE = function (customerId: string | number) {
  return `/api/customers/${customerId}/winning-numbers` as const
}
export const CUSTOMERS_WINNING_NUMBERS_DELETE = function (winningNumberId: string | number) {
  return `/api/customers/winning-numbers/${winningNumberId}` as const
}
export const CUSTOMERS_WINNING_NUMBERS_BY_YEAR = function (year: number) {
  return `/api/customers/winning-numbers/year/${year}` as const
}
export const CUSTOMERS_WINNING_NUMBERS_SEARCH = '/api/customers/winning-numbers/search' as const
export const CUSTOMERS_WINNING_NUMBERS_LIST = '/api/customers/winning-numbers' as const
export const CUSTOMERS_WINNING_NUMBERS_BULK = '/api/customers/winning-numbers/bulk' as const

export const DONATORS_LIST = '/api/donators' as const
export const DONATORS_CREATE = '/api/donators' as const
export const DONATORS_RETRIEVE = function (id: string | number) {
  return `/api/donators/${id}` as const
}
export const DONATORS_UPDATE = function (id: string | number) {
  return `/api/donators/${id}` as const
}
export const DONATORS_DELETE = function (id: string | number) {
  return `/api/donators/${id}` as const
}
export const DONATORS_LOGO = function (id: string | number) {
  return `/api/donators/${id}/logo` as const
}

export const DONATOR_IMPORT_STATUS = '/api/donators/import/status' as const
export const DONATOR_IMPORT_PREVIEW = '/api/donators/import/preview' as const
export const DONATOR_IMPORT_COMMIT = '/api/donators/import/commit' as const

export const ITEMS_LIST = '/api/items' as const
export const ITEMS_CREATE = '/api/items' as const
export const ITEMS_RETRIEVE = function (id: string | number) {
  return `/api/items/${id}` as const
}
export const ITEMS_UPDATE = function (id: string | number) {
  return `/api/items/${id}` as const
}
export const ITEMS_DELETE = function (id: string | number) {
  return `/api/items/${id}` as const
}
export const ITEMS_BY_DONATOR = function (donatorId: string | number) {
  return `/api/items/donator/${donatorId}` as const
}
export const ITEMS_BLOCKS_CREATE = function (itemId: string | number) {
  return `/api/items/${itemId}/blocks` as const
}
export const ITEMS_BLOCKS_DELETE = function (assignmentId: string | number) {
  return `/api/items/blocks/${assignmentId}` as const
}

export const BLOCKS_LIST = '/api/blocks' as const
export const BLOCKS_CREATE = '/api/blocks' as const
export const BLOCKS_RETRIEVE = function (id: string | number) {
  return `/api/blocks/${id}` as const
}
export const BLOCKS_UPDATE = function (id: string | number) {
  return `/api/blocks/${id}` as const
}
export const BLOCKS_DELETE = function (id: string | number) {
  return `/api/blocks/${id}` as const
}

export const DRAWS_EXECUTE = function (year: number) {
  return `/api/draws/${year}` as const
}
export const DRAWS_LATEST = function (year: number) {
  return `/api/draws/${year}/latest` as const
}
export const DRAWS_ALL = function (year: number) {
  return `/api/draws/${year}/all` as const
}
export const DRAWS_BY_ID = function (drawId: string | number) {
  return `/api/draws/id/${drawId}` as const
}
export const DRAW_ASSIGNMENTS_UPDATE = function (assignmentId: string | number) {
  return `/api/draw-assignments/${assignmentId}` as const
}
export const DRAW_ASSIGNMENT_ACCEPT_CHANGE = function (assignmentId: string | number) {
  return `/api/draw-assignments/${assignmentId}/accept-change` as const
}
export const DRAW_ASSIGNMENT_REJECT_CHANGE = function (assignmentId: string | number) {
  return `/api/draw-assignments/${assignmentId}/reject-change` as const
}

export const DELIVERY_METHODS_LIST = function (year: number) {
  return `/api/delivery-methods/${year}` as const
}
export const DELIVERY_METHODS_CREATE = function (year: number) {
  return `/api/delivery-methods/${year}/custom` as const
}
export const DELIVERY_METHODS_DELETE = function (methodId: string | number) {
  return `/api/delivery-methods/custom/${methodId}` as const
}

export const EXPORTS_DRAWS = function (year: number) {
  return `/api/exports/draws/${year}` as const
}
export const EXPORTS_DRAWS_ALL = '/api/exports/draws' as const
export const EXPORTS_TYPES = function (year: number) {
  return `/api/exports/draws/${year}/types` as const
}
export const EXPORTS_DOWNLOAD = function (year: number, type: string) {
  return `/api/exports/draws/${year}/${type}` as const
}
export const EXPORTS_PRINT_SHOP = function (year: number) {
  return `/api/exports/print-shop/${year}` as const
}
export const EXPORTS_PERSON_CUSTOMER = function (customerId: number) {
  return `/api/exports/persons/customers/${customerId}` as const
}
export const EXPORTS_PERSON_DONOR = function (donatorId: number) {
  return `/api/exports/persons/donors/${donatorId}` as const
}

// User Admin Routes
export const USERS_LIST = '/api/auth/users' as const
export const USERS_CREATE = '/api/auth/users' as const
export const USERS_RETRIEVE = function (id: string | number) {
  return `/api/auth/users/${id}` as const
}
export const USERS_UPDATE = function (id: string | number) {
  return `/api/auth/users/${id}` as const
}
export const USERS_DELETE = function (id: string | number) {
  return `/api/auth/users/${id}` as const
}
export const USERS_RESET_PASSWORD = function (id: string | number) {
  return `/api/auth/users/${id}/reset-password` as const
}
export const USERS_SET_PERMISSIONS = function (id: string | number) {
  return `/api/auth/users/${id}/permissions` as const
}

// Organization Admin Routes (Super Admin only)
export const ORGANIZATIONS_LIST = '/api/admin/organizations' as const
export const ORGANIZATIONS_CREATE = '/api/admin/organizations' as const
export const ORGANIZATIONS_DELETE = function (id: string) {
  return `/api/admin/organizations/${id}` as const
}
export const ORGANIZATIONS_RESTORE = function (id: string) {
  return `/api/admin/organizations/${id}/restore` as const
}
export const ORGANIZATIONS_CHECK_SLUG = function (slug: string) {
  return `/api/admin/organizations/check-slug/${encodeURIComponent(slug)}` as const
}
export const ORGANIZATIONS_PLATFORM_STATS = '/api/admin/organizations/platform-stats' as const
export const ORGANIZATIONS_USAGE_STATS = '/api/admin/organizations/usage-stats' as const
export const ORGANIZATIONS_PWA_ENABLED = function (id: string) {
  return `/api/admin/organizations/${id}/pwa-enabled` as const
}
export const ORGANIZATIONS_XLSX_IMPORT = function (id: string) {
  return `/api/admin/organizations/${id}/xlsx-import` as const
}
// App Settings Admin Routes (Super Admin only)
export const APP_SETTINGS_DEMO_FEATURE = '/api/admin/settings/demo-feature' as const
export const APP_SETTINGS_XLSX_IMPORT = '/api/admin/settings/xlsx-import' as const
export const APP_SETTINGS_DEMO_ORG_LIFETIME = '/api/admin/settings/demo-org-lifetime' as const
export const APP_SETTINGS_DEMO_ORG_PWA_DEFAULT = '/api/admin/settings/demo-org-pwa-default' as const
export const APP_SETTINGS_RETENTION_DEFAULTS = '/api/admin/settings/retention-defaults' as const
export const APP_SETTINGS_RETENTION_DEFAULTS_PREVIEW =
  `${APP_SETTINGS_RETENTION_DEFAULTS}/preview` as const
export const APP_SETTINGS_ORG_RETENTION_DAYS = '/api/admin/settings/org-retention-days' as const
export const APP_SETTINGS_ORG_RETENTION_PREVIEW = `${APP_SETTINGS_ORG_RETENTION_DAYS}/preview` as const

/** Name of the JS-readable double-submit CSRF cookie set by the backend alongside the HttpOnly refresh cookie (AT-285). */
export const AUTH_CSRF_COOKIE_NAME = 'csrf_refresh_token' as const
/** Request header that must echo the CSRF cookie on `/api/auth/refresh` and `/api/auth/logout`. */
export const AUTH_CSRF_HEADER_NAME = 'X-CSRF-TOKEN' as const
