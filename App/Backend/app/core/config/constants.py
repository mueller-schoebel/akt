"""Application Constants - Definitions only, no business logic."""

from datetime import timedelta

# Request-body size limits (F-5 of the 2026-12-05 security audit).
# Global cap for every request body (Flask MAX_CONTENT_LENGTH, env-overridable
# via MAX_CONTENT_LENGTH); 1 MiB is far above any JSON form payload.
DEFAULT_MAX_CONTENT_LENGTH_BYTES: int = 1024 * 1024
# Headroom a multipart upload route adds on top of its file-size cap for the
# boundaries, part headers and other form fields, so a file of exactly the cap
# still reaches the route's own (more specific) size check.
MULTIPART_OVERHEAD_BYTES: int = 64 * 1024

ADVENT_DAYS_MIN: int = 1
ADVENT_DAYS_MAX: int = 24

ITEM_NAME_MAX_LENGTH: int = 200
ITEM_QUANTITY_MIN: int = 1
ITEM_UNIT_PRICE_MIN: float = 0.0
ITEM_NOTES_MAX_LENGTH: int = 5000
ITEM_RAFFLE_START_DAY_DEFAULT: int = 1
ITEM_RAFFLE_END_DAY_DEFAULT: int = 24

USERNAME_MIN_LENGTH: int = 3
USERNAME_MAX_LENGTH: int = 50
EMAIL_MAX_LENGTH: int = 255
PASSWORD_MIN_LENGTH: int = 8
PASSWORD_MAX_LENGTH: int = 128
USER_ROLE_MAX_LENGTH: int = 20
DEFAULT_USER_ROLE: str = "user"
DEFAULT_USER_IS_ACTIVE: bool = True
USER_CLEANUP_OLD_DAYS: int = 365

DONATOR_NAME_MAX_LENGTH: int = 100
DONATOR_STREET_MAX_LENGTH: int = 100
DONATOR_HOUSE_NUMBER_MAX_LENGTH: int = 20
DONATOR_CITY_MAX_LENGTH: int = 100
DONATOR_POSTAL_CODE_MAX_LENGTH: int = 10
DONATOR_PHONE_MAX_LENGTH: int = 20
DONATOR_EMAIL_MAX_LENGTH: int = 120

CUSTOMER_FIRST_NAME_MAX_LENGTH: int = 100
CUSTOMER_LAST_NAME_MAX_LENGTH: int = 100
CUSTOMER_EMAIL_MAX_LENGTH: int = 255
CUSTOMER_PHONE_MAX_LENGTH: int = 50
CUSTOMER_STREET_MAX_LENGTH: int = 200
CUSTOMER_CITY_MAX_LENGTH: int = 100
CUSTOMER_POSTAL_CODE_MAX_LENGTH: int = 20

BLOCK_NAME_MAX_LENGTH: int = 100

DRAW_ASSIGNMENT_QUANTITY_MIN: int = 1
DRAW_ASSIGNMENT_STATUS_DEFAULT: str = "offen"
DRAW_ASSIGNMENT_STATUS_MAX_LENGTH: int = 20
DRAW_ASSIGNMENT_DELIVERY_METHOD_DEFAULT: str = "Versand"
DRAW_ASSIGNMENT_DELIVERY_METHOD_MAX_LENGTH: int = 100
DRAW_ASSIGNMENT_STATUSES: list[str] = ["offen", "verteilt", "problem"]

DEFAULT_DELIVERY_METHODS: list[str] = ["Versand", "Abholung"]
DELIVERY_METHOD_NAME_MAX_LENGTH: int = 100

TOKEN_JTI_MAX_LENGTH: int = 36
TOKEN_TYPE_MAX_LENGTH: int = 10
TOKEN_TYPE_ACCESS: str = "access"
TOKEN_TYPE_REFRESH: str = "refresh"
# Marker row (jti == family id) that revokes every token of one session family (AT-326).
TOKEN_TYPE_FAMILY: str = "family"

PAGINATION_DEFAULT_PAGE: int = 1
PAGINATION_DEFAULT_PER_PAGE: int = 50

USER_ROLES: list[str] = ["user", "admin"]
DEFAULT_USER_ROLES: list[str] = ["user"]

# AT-137: feature-based granular permissions, settable per org user,
# combinable, and independent of the coarse `User.role` above. New
# features are added here (no DB migration needed — see
# UserPermission). There is deliberately no "users" feature: user
# management is admin-only (owner decision 2026-10-29, AT-353).
PERMISSION_FEATURES: list[str] = [
    "items",
    "customers",
    "donors",
    "draws",
    "reports",
    "analytics",
]
PERMISSION_FEATURE_MAX_LENGTH: int = 50

# AT-353: every feature is split into a read and a write level. A grant row
# stores "<feature>:<level>" (e.g. "donors:read") in UserPermission.feature,
# so the table and its unique constraint stay unchanged. "write" always
# implies "read" — the service adds the read row whenever write is granted.
PERMISSION_LEVEL_READ: str = "read"
PERMISSION_LEVEL_WRITE: str = "write"
PERMISSION_LEVELS: list[str] = [PERMISSION_LEVEL_READ, PERMISSION_LEVEL_WRITE]
PERMISSION_KEY_SEPARATOR: str = ":"
PERMISSION_KEYS: list[str] = [
    f"{feature}{PERMISSION_KEY_SEPARATOR}{level}"
    for feature in PERMISSION_FEATURES
    for level in PERMISSION_LEVELS
]
# HTTP methods that only need the read level; every other method needs write.
PERMISSION_READ_METHODS: frozenset[str] = frozenset({"GET", "HEAD", "OPTIONS"})

YEAR_CONTEXT_PRIMARY_ID: int = 1

# Structured logging event tags — the `event` field on log `extra=`, shared
# between App/Backend/app/core/config/logging.py's request-completion hook
# and the call sites that log domain events (errors, JWT failures, admin
# seeding). Machine-readable and stable, unlike free-text log messages.
LOG_EVENT_API_REQUEST: str = "api.request"
LOG_EVENT_API_ERROR: str = "api.error"
LOG_EVENT_JWT_TOKEN_EXPIRED: str = "jwt.token_expired"
LOG_EVENT_JWT_TOKEN_INVALID: str = "jwt.token_invalid"
LOG_EVENT_JWT_TOKEN_MISSING: str = "jwt.token_missing"
LOG_EVENT_JWT_TOKEN_REVOKED: str = "jwt.token_revoked"
LOG_EVENT_JWT_PRINCIPAL_REJECTED: str = "jwt.principal_rejected"
LOG_EVENT_JWT_CSRF_INVALID: str = "jwt.csrf_invalid"
LOG_EVENT_JWT_REFRESH_REUSE: str = "jwt.refresh_reuse"
LOG_EVENT_JWT_REFRESH_REUSE_BLOCKED: str = "jwt.refresh_reuse_blocked"
LOG_EVENT_JWT_REFRESH_RACE: str = "jwt.refresh_race"
LOG_EVENT_JWT_REFRESH_RATE_LIMITED: str = "jwt.refresh_rate_limited"
LOG_EVENT_JWT_SESSION_EXPIRED: str = "jwt.session_expired"
LOG_EVENT_JWT_CUSTOMER_REFRESH_REJECTED: str = "jwt.customer_refresh_rejected"
LOG_EVENT_ADMIN_SEED_SKIPPED: str = "admin.seed_skipped"
LOG_EVENT_ADMIN_SEED_CREATED: str = "admin.seed_created"
LOG_EVENT_ADMIN_SEED_FAILED: str = "admin.seed_failed"
LOG_EVENT_HEALTH_CHECK_FAILED: str = "health.check_failed"
# AT-310 audit token broker; `audit.access_denied` (field `reason`) is the
# alert hook for access outside the audit window or with a wrong key.
LOG_EVENT_AUDIT_TOKEN_ISSUED: str = "audit.token_issued"
LOG_EVENT_AUDIT_ACCESS_DENIED: str = "audit.access_denied"
LOG_EVENT_AUDIT_TOKENS_REVOKED: str = "audit.tokens_revoked"
LOG_EVENT_AUDIT_BROKER_LOCKOUT: str = "audit.broker_lockout"
LOG_EVENT_AUDIT_PASSWORD_LOGIN_REFUSED: str = "audit.password_login_refused"
LOG_EVENT_AUDIT_ACTION_FORBIDDEN: str = "audit.action_forbidden"
# #868 admin-privilege actions on other accounts (fields actor_id, target_id,
# organization_id, action; ids only, no email or username).
LOG_EVENT_AUDIT_ADMIN_PRIVILEGED_ACTION: str = "audit.admin_privileged_action"
LOG_EVENT_AUDIT_ADMIN_REAUTH_FAILED: str = "audit.admin_reauth_failed"
LOG_EVENT_AUDIT_ADMIN_REAUTH_MISSING: str = "audit.admin_reauth_missing"
# Breach of the shared current-password rate limit (fields actor_id,
# principal_type, endpoint, method).
LOG_EVENT_AUDIT_REAUTH_RATE_LIMITED: str = "audit.reauth_rate_limited"
# Demo mode (AT-152 hardening). Every event carries client_ip (socket peer or
# trusted-proxy X-Forwarded-For) and, where known, org_id and outcome.
LOG_EVENT_DEMO_START: str = "demo.start"
LOG_EVENT_DEMO_START_REJECTED: str = "demo.start_rejected"
LOG_EVENT_DEMO_RATE_LIMITED: str = "demo.rate_limited"
LOG_EVENT_DEMO_ACTION_DENIED: str = "demo.action_denied"
LOG_EVENT_AUTH_LOGIN_FAILED: str = "auth.login_failed"
# #1069 security signals (ids, principal_type, client_ip only; never email or name):
# admin/super-admin login, customer login failure, super-admin organization action.
LOG_EVENT_AUTH_LOGIN_SUCCEEDED: str = "auth.login_succeeded"
LOG_EVENT_CUSTOMER_AUTH_LOGIN_FAILED: str = "customer_auth.login_failed"
LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION: str = "audit.super_admin_org_action"
# #1076 (SD-02) refused winning-number claim: error_code, client IP, slug, UA family;
# never the claim secret or the winning number.
LOG_EVENT_CUSTOMER_CLAIM_FAILED: str = "customer_claim.failed"
# #85 accepted claim of a blank ticket whose year already has a draw: org slug, year and
# winning number; no account or customer id, email, client IP or claim secret.
LOG_EVENT_CUSTOMER_CLAIM_LATE: str = "customer_claim.late"
LOG_EVENT_TRUSTED_PROXIES_UNSET: str = "config.trusted_proxies_unset"
# #1084 (SD-08) every successful export/download of tombola or person data: export type,
# record_count and ids only (actor, principal type, organization, client IP); never contents.
LOG_EVENT_EXPORT_CREATED: str = "export.created"
# An hourly file of client_ip_log.py has reached a size limit, so events may be missing in it.
LOG_EVENT_SECURITY_LOG_FULL: str = "audit.log_file_full"
# Logger of deletion/retention runs, outside the `app` tree; configure_logging wires it (SD-20).
RETENTION_AUDIT_LOGGER: str = "retention.audit"

# Role of the demo-org visitor principal (AT-152 hardening). Never granted to a
# real user; see app/core/shared/utils/demo_access.py for what it may do.
DEMO_ROLE: str = "demo"

# Connection-pool health options shared by every SQLAlchemy engine (default bind,
# "org" bind, per-org engines). `pool_pre_ping` transparently replaces a
# connection the DB/proxy dropped while idle instead of surfacing a 500; the
# recycle interval stays below typical idle-timeouts of proxies/NAT gateways.
DB_POOL_PRE_PING: bool = True
DB_POOL_RECYCLE_SECONDS: int = 1800
DB_HIDE_PARAMETERS: bool = True


# Customer-portal (CustomerAccount) token lifetimes, separate from the shorter
# User/SuperAdmin ones in the app config. The refresh token is an HttpOnly cookie
# rotated via /account/session/refresh (#996). The access token stays at 1 h until
# the PWA refreshes silently (#996 PR 3); then it drops to 15 min (decision E2).
CUSTOMER_ACCESS_TOKEN_EXPIRES: timedelta = timedelta(hours=1)
CUSTOMER_REFRESH_TOKEN_EXPIRES: timedelta = timedelta(days=30)


# AT-326: absolute session lifetime (measured from login via the ``auth_time``
# claim, never extended by rotation) and the multi-tab race tolerance. Both are
# overridable via Config (env AUTH_SESSION_MAX_AGE / AUTH_REFRESH_REUSE_GRACE, seconds).
DEFAULT_AUTH_SESSION_MAX_AGE: timedelta = timedelta(days=30)
DEFAULT_REFRESH_REUSE_GRACE: timedelta = timedelta(seconds=10)
# #996: absolute lifetime of a customer-portal session (own key so the org/super-admin
# AUTH_SESSION_MAX_AGE never shortens or lengthens it); overridable via Config CUSTOMER_SESSION_MAX_AGE.
DEFAULT_CUSTOMER_SESSION_MAX_AGE: timedelta = timedelta(days=30)
