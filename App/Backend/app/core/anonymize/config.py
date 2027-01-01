"""Decisions of the PII inventory (D1-D17) as named, easy-to-change constants.

D1-D12, D16 and D17 were decided on 2026-10-22 (D1: the result must be
anonymized, not just pseudonymized; D3/D5 changed accordingly); D13-D15 are
still open.

The inventory (``Docs/documentation/ops/security/pii-inventory/``) is a DRAFT; each
constant below carries the draft's technical default and the decision id it
belongs to. Nothing here resolves a legal question: change the value, not the
engine, once the responsible party decides. Decisions that are expressed per
column (D6 item names, D7 donors, D8 org name/slug, D9 push, D10 logins, D13
free text) are changed in ``rules_*.py`` instead (see the how-to doc).
"""

# --- D2: lifetime of the pseudonym key K (decided 2026-10-22) --------------
# "per_run": K is generated fresh for every run when none is supplied and is
# dropped afterwards (no linkage between runs). "persistent": K must be
# supplied (env/file) so pseudonyms stay stable between runs.
PSEUDONYM_KEY_POLICY = "per_run"
PSEUDONYM_KEY_ENV = "ANONYMIZE_PSEUDONYM_KEY"
PSEUDONYM_KEY_MIN_LENGTH = 16

# --- D3: remap technical ids (integer / UUID) on every run (decided 2026-10-22)
# True: primary keys of personal/business tables get new values per run,
# consistently across all foreign keys (also cross-schema) and the references
# below. Organization ids (and so the ``org_<uuid>`` schema names) are kept:
# organizations are not persons and their name/slug are kept anyway (D8).
REMAP_TECHNICAL_IDS = True
REMAP_EXCLUDED_TABLES = frozenset({"organizations", "app_settings"})
# Id references that are not declared as foreign keys:
# (scope, table) of the referenced id -> ((scope, table, column), ...)
NON_FK_ID_REFERENCES = {
    ("public", "customer_account"): (("org_*", "customer", "portal_account_id"),),
}

# --- D4: how coarse are postal codes (digits kept, rest from K) (decided 2026-10-22)
PLZ_KEEP_DIGITS = 2

# --- D5: timestamps (decided 2026-10-22) -------------------------------------
# "shift_per_org": every date/time column of one organization moves by one
# offset derived from the per-run key (|offset| between 1 and N days, random
# sign); order and intervals within an org stay intact. "keep" and
# "truncate_day" remain for diagnosis only - "keep" fails the linkage proof.
TIMESTAMP_MODE = "shift_per_org"
TIMESTAMP_SHIFT_MAX_DAYS = 30
# Date columns with tombola-calendar meaning (day of Advent), never shifted.
# Integer business fields (year, raffle_*_day, start_day/end_day) are not
# date columns and are never touched either.
TIMESTAMP_SHIFT_EXCLUDED = frozenset(
    {("draw_assignments", "draw_date"), ("demo_calendar_override", "simulated_date")}
)
# Keys inside JSON_MAP columns that hold timestamps and are shifted too.
TIMESTAMP_JSON_KEYS = frozenset({"requested_at"})
# public tables whose rows belong to one organization (use that org's offset).
PUBLIC_ORG_COLUMNS = {
    "organizations": "id",
    "user": "organization_id",
    "usage_events": "org_id",
    "customer_account_org_link": "organization_id",
}

# --- D16: automated anonymity proof per run (decided 2026-10-22) ----------
K_ANONYMITY_MIN = 5
NAME_LENGTH_CLASSES = (8, 12, 16)
WINNING_NUMBER_BUCKET_MAX = 3
# Anonymized customers that match exactly one raw customer on QIs + created_at.
LINKAGE_MAX_UNIQUE_MATCHES = 0

# --- D11: legacy tables in ``public`` (decided 2026-10-22) -----------------
# "abort_if_not_empty": run aborts when a legacy table holds rows.
# "apply_rules": legacy tables are anonymized like their org counterparts.
LEGACY_TABLE_POLICY = "abort_if_not_empty"

# --- D17: which organizations are mirrored (decided 2026-10-22) -------------
# False: soft-deleted orgs (deleted_at set) are removed incl. their schema.
MIRROR_SOFT_DELETED_ORGS = False
MIRROR_DEMO_ORGS = True

# --- Draft details that contradict each other in the inventory --------------
# The e-mail pseudonym is drafted with a per-table prefix (c-/d-/a-/u-), while
# global rule G2 wants the same output across tables. True follows the table
# format; the hex part is identical either way. False uses one prefix.
PSEUDO_EMAIL_PREFIX_PER_TABLE = True

# --- Fixed values -------------------------------------------------------------
UNUSABLE_PASSWORD_HASH = "!anonymized-unusable"  # noqa: S105  # nosec B105 - not a credential
APP_SETTINGS_ALLOWLIST = frozenset(
    {
        "demo_feature_enabled",
        "demo_org_lifetime_minutes",
        "demo_org_pwa_default_enabled",
        "job_last_attempt_apply_retention",
        "job_last_attempt_purge_expired_tokens",
        "job_last_attempt_purge_expired_usage_events",
        "job_last_attempt_purge_stale_pii",
        "job_last_success_apply_retention",
        "job_last_success_purge_expired_tokens",
        "job_last_success_purge_expired_usage_events",
        "job_last_success_purge_stale_pii",
        "org_retention_days",
        "retention_default_customer_months",
        "retention_default_donor_months",
        "xlsx_import_enabled",
    }
)
# Flags an organization may override; its rows are keyed ``<flag>:<organization id>``
# (org_feature_flag.py, #48). Organization ids are kept, see REMAP_EXCLUDED_TABLES.
APP_SETTINGS_ORG_OVERRIDE_FLAGS = frozenset({"xlsx_import_enabled"})
STAGING_MARKER = "anonymize-staging"
STATE_IN_PROGRESS = f"{STAGING_MARKER};state=in-progress"
STATE_DONE = f"{STAGING_MARKER};state=done"
TEXT_LENGTH_CLASSES = (20, 100, 500, 2000)
# Columns with a UNIQUE constraint that pseudonyms must keep satisfiable (G3).
UNIQUE_PSEUDO_COLUMNS = frozenset(
    {("customer_account", "email"), ("user", "username"), ("user", "email")}
)
EMAIL_PREFIX_BY_TABLE = {
    "customer": "c",
    "donators": "d",
    "customer_account": "a",
    "user": "u",
}
