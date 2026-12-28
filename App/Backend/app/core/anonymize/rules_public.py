"""Rules for the active shared ``public`` schema tables.

Mirrors the PII inventory (public-schema.md) column by column; a test compares both.
See ``Docs/documentation/ops/security/anonymize-db.md`` for how to add columns.
"""

from app.core.anonymize.rule_spec import TableRules

PUBLIC_RULES: TableRules = {
    "user": {
        "created_at": ("TECH", "KEEP"),
        "email": ("DIRECT", "PSEUDO(K,email)"),
        "id": ("TECH", "KEEP"),
        "is_active": ("BIZ", "KEEP"),
        "last_login": ("BEHAV", "KEEP"),
        "organization_id": ("TECH", "KEEP"),
        "password_hash": ("CRED", "UNUSABLE_HASH"),
        "role": ("BIZ", "KEEP"),
        "token_version": ("TECH", "KEEP"),
        "username": ("DIRECT", "PSEUDO(K,username)"),
    },
    "super_admin": {
        "created_at": ("TECH", "KEEP"),
        "email": ("DIRECT", "DELETE_ROWS"),
        "id": ("TECH", "KEEP"),
        "password_hash": ("CRED", "DELETE_ROWS"),
        "token_version": ("TECH", "KEEP"),
        "username": ("DIRECT", "DELETE_ROWS"),
    },
    "customer_account": {
        "created_at": ("TECH", "KEEP"),
        "email": ("DIRECT", "PSEUDO(K,email)"),
        "first_name": ("DIRECT", "DUMMY_NAME(len)"),
        "id": ("TECH", "KEEP"),
        "last_name": ("DIRECT", "DUMMY_NAME(len)"),
        "notify_on_door_open": ("BEHAV", "KEEP"),
        "notify_on_win": ("BEHAV", "KEEP"),
        "password_hash": ("CRED", "UNUSABLE_HASH"),
        "token_version": ("TECH", "KEEP"),
        "updated_at": ("TECH", "KEEP"),
    },
    "customer_account_org_link": {
        "customer_account_id": ("TECH", "KEEP"),
        "first_claimed_at": ("TECH", "KEEP"),
        "id": ("TECH", "KEEP"),
        "organization_id": ("TECH", "KEEP"),
    },
    "token_blacklist": {
        "customer_account_id": ("TECH", "DELETE_ROWS"),
        "expires_at": ("BEHAV", "DELETE_ROWS"),
        "family_id": ("CRED", "DELETE_ROWS"),
        "id": ("TECH", "KEEP"),
        "jti": ("CRED", "DELETE_ROWS"),
        "revoked_at": ("BEHAV", "DELETE_ROWS"),
        "token_type": ("CRED", "DELETE_ROWS"),
        "user_id": ("TECH", "DELETE_ROWS"),
    },
    "user_permissions": {
        "created_at": ("TECH", "KEEP"),
        "feature": ("BIZ", "KEEP"),
        "id": ("TECH", "KEEP"),
        "user_id": ("TECH", "KEEP"),
    },
    "push_subscription": {
        "auth": ("CRED", "DELETE_ROWS"),
        "consent_timestamp": ("BEHAV", "DELETE_ROWS"),
        "created_at": ("TECH", "KEEP"),
        "customer_account_id": ("TECH", "KEEP"),
        "endpoint": ("CRED", "DELETE_ROWS"),
        "id": ("TECH", "KEEP"),
        "p256dh": ("CRED", "DELETE_ROWS"),
        "user_agent": ("QUASI", "DELETE_ROWS"),
    },
    "organizations": {
        "created_at": ("TECH", "KEEP"),
        "currency": ("BIZ", "KEEP"),
        "customer_retention_months": ("BIZ", "KEEP"),
        "deleted_at": ("TECH", "KEEP"),
        "donor_retention_months": ("BIZ", "KEEP"),
        "id": ("TECH", "KEEP"),
        "is_demo": ("BIZ", "KEEP"),
        "name": ("ORG", "KEEP"),
        "pwa_enabled": ("BIZ", "KEEP"),
        "slug": ("ORG", "KEEP"),
    },
    "app_settings": {
        "key": ("BIZ", "KEEP"),
        "value": ("BIZ", "KEEP"),
    },
    "usage_events": {
        "created_at": ("TECH", "KEEP"),
        "event_type": ("BEHAV", "KEEP"),
        "id": ("TECH", "KEEP"),
        "org_id": ("TECH", "KEEP"),
        "year": ("BEHAV", "KEEP"),
    },
}
