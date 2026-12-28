# Audit Accounts and Token Broker

How AI audit runs (major audit AT-303, usability AT-307, pen test, persona UAT) get logged-in access to the
**test environment** without ever holding a password (AT-310). Production is never involved.

## Overview

- Dedicated **audit organizations** `audit-org-a` and `audit-org-b` (two, so tenant separation can be tested),
  seeded with the fictitious demo data set. Write flows only run there. The slug prefix `audit-` is reserved:
  normal org creation refuses it, and `provision` only reuses orgs whose ids it recorded itself.
- One **account per persona** with the smallest role the flows need. Passwords are random, stored only as a
  bcrypt hash and never shown. **Password logins into audit accounts are always refused** (every account in an
  `audit-*` org, the audit super admin, the audit customer), so the only way in is a broker token.
- A **token broker** in the test backend (`POST /api/audit/token`) hands out a short-lived **access token** for a
  persona. Callers authenticate with a **broker key**. No refresh token, no cookie, no password.
- `POST /api/audit/revoke` ends every token the broker has issued. Each routine calls it at the end of a run.

## Personas and roles

| Persona (`persona`) | Account | Scope | Role / rights |
| --- | --- | --- | --- |
| `organisator` | `audit-organisator` | each audit org (`org_slug` required) | `admin` (Organisator/Admin) |
| `helfer` | `audit-helfer` | each audit org (`org_slug` required) | `user` with feature `customers` only |
| `super-admin` | `audit-superadmin` | platform, only with `enable --allow-super-admin` | super admin, writes limited (below) |
| `kunde` | `audit-kunde@audit.example.org` | customer PWA, linked to `audit-org-a` only | customer account, no notifications |

Donors (Spender) have no login in the application, so there is no Spender account; donor flows are audited
through the `organisator` persona. Mails to `audit.example.org` (reserved example domain) go nowhere.

## Safety gates

The broker answers only if **all** of these hold:

1. `AUDIT_BROKER_ENABLED=true` in the backend environment. Otherwise the routes are not even registered
   (production never sets it).
2. The connected database carries the marker comment `tombola-test-environment` (the same marker as
   [`flask create-test-accounts`](test-environment-accounts.md)); otherwise `404 audit.broker_unavailable`.
3. The header `X-Audit-Broker-Key` matches the installed key; otherwise `401 audit.broker_key_invalid`.
   Only **well-formed** wrong keys (43-128 URL-safe characters) count, per client IP and atomically, also with
   the window closed. At 10 from one IP all audit tokens are revoked and `audit.broker_lockout` is logged; the
   window stays open, so a stranger cannot shut an audit down by sending empty requests.
4. For `/token`: the audit window is open (`403 audit.window_closed`), and for `super-admin` the window was
   opened with `--allow-super-admin` (`403 audit.super_admin_not_allowed`).
5. The body is a JSON object with string `persona` (and `org_slug`), the persona is in the table above and
   `org_slug` is a recorded audit org; otherwise `400 audit.persona_invalid`.

Tokens live at most 15 minutes and never past the end of the window, carry `audit: true` and one shared token
family, so revocation and closing the window kill all of them at once. Rate limit: 30 requests per 15 minutes
per IP and endpoint.

### What an audit token may not do

A request guard on every route (also without the broker) refuses with `403 audit.action_forbidden`:

- for every persona: profile changes (password, e-mail), creating, editing, deleting or resetting users,
  changing user permissions, creating organizations;
- for `super-admin`: every write that is not scoped to an audit organization (`organization_id` in the path),
  e.g. platform settings, org creation, ClamAV. Reading stays allowed.

`provision`, `rotate` and `disable` additionally deactivate and scrub any non-persona user found in an audit org.

## Threat model

| Leak | Impact | Limit |
| --- | --- | --- |
| Broker key | Tokens for the audit personas | Test environment only, only while the window is open, only the audit accounts; rotate the key and `disable` |
| Broker key + `--allow-super-admin` window | Super admin **reads all organizations** of the test environment | Anonymized mirror data only (AT-258); writes only on audit orgs; use the flag only for runs that need it |
| Access token | Acts as one persona | At most 15 minutes and the window, revoked at run end, no refresh, cannot change credentials |
| Audit account password | None | Random, never output, password login refused anyway |
| Report text with secrets | Exposure in Jira/PR | Output filter `scripts/audit/redact.py` before saving |

Test data inside pages could carry prompt injection. The agent only ever holds the access token and the broker
key, both test-only and short-lived, and its output passes the redaction filter.

## Commands (on the test host)

All subcommands need the database marker and `--confirm-database <db>`; run them in the backend container.

```bash
flask audit-accounts provision --confirm-database <db>        # orgs + persona accounts, idempotent
flask audit-accounts rotate-broker-key --confirm-database <db> # prints a new key ONCE
flask audit-accounts rotate-broker-key --confirm-database <db> --key-stdin  # install a known key, prints nothing
flask audit-accounts enable --confirm-database <db> --minutes 180 [--allow-super-admin]  # open the window
flask audit-accounts disable --confirm-database <db>           # close the window, revoke all audit tokens
flask audit-accounts revoke --confirm-database <db>            # revoke all audit tokens
flask audit-accounts rotate --confirm-database <db>            # new random passwords + revoke
flask audit-accounts status --confirm-database <db>            # window, super-admin flag, failed key attempts
```

`--key-stdin` accepts only keys in the `secrets.token_urlsafe(32)` format. `flask create-test-accounts` leaves the
audit orgs and the audit super admin alone.

## Runbook

### One-time setup

1. Set `AUDIT_BROKER_ENABLED=true` in the **test** backend environment only (never in production).
2. `provision`, then `rotate-broker-key` and store the printed key in the secret manager.
3. Routine environment (claude.ai routine settings, environment variables): `AUDIT_BROKER_URL`
   (base URL of the test environment) and `AUDIT_BROKER_KEY`. Nothing else: no passwords, no production values.
4. Local agent sessions (optional): agents may not source the repo's `.env`, so the client can read both
   variables from a dedicated file instead. Both always come from one source: the environment if both are set
   there, otherwise the file if neither is. Exactly one in the environment is an error (exit 2), so a stale
   `AUDIT_BROKER_URL` can never redirect a key held in the file:

   ```bash
   mkdir -p ~/.config/tombola && chmod 700 ~/.config/tombola
   install -m 600 /dev/null ~/.config/tombola/audit.env
   # then edit the file and add exactly these two lines:
   #   AUDIT_BROKER_URL=https://<test environment>
   #   AUDIT_BROKER_KEY=<broker key>
   ```

   The path can be overridden with `AUDIT_BROKER_ENV_FILE`; if that override points to a missing file the client
   reports "not found" instead of falling through. The file is parsed as plain UTF-8 `KEY=VALUE` text (a BOM,
   optional quotes and `#` comments are tolerated), never sourced or expanded; every key other than the two is
   ignored, and either of the two appearing twice is an error. The client refuses the file unless it is a regular
   file (a symlink only if its target passes the same checks) owned by the current user with mode `0600` or
   narrower, inside a directory owned by the current user that is not group/world-writable (`chmod 700` above).
   The key must be 43-128 URL-safe characters; the URL must not contain credentials (`user:password@`). Error
   messages name the path and the failed check, never the contents. The intended narrow agent permission is an
   allow rule for `python3 scripts/audit/get_audit_token.py *` only; agents should not get a rule that lets them read the file itself.

### Per audit run

1. Before the run (human or host timer): `provision` (idempotent), then `enable --minutes <run length>`; add
   `--allow-super-admin` only if the run needs the super-admin persona.
2. The routine gets tokens with the client and passes only the token to its tools:

   ```bash
   TOKEN=$(python3 scripts/audit/get_audit_token.py token --persona organisator --org audit-org-a)
   curl -H "Authorization: Bearer $TOKEN" "$AUDIT_BROKER_URL/api/auth/profile"
   ```

   A token lasts 15 minutes; fetch a new one when it expires. On `audit.window_closed` stop and report.
3. At the end, always: `python3 scripts/audit/get_audit_token.py revoke`.
4. Before saving a report, ticket or PR body: `python3 scripts/audit/redact.py --check report.md`
   (exit 1 if anything would be masked), then write the output of `redact.py report.md`. It masks tokens,
   Basic/Digest auth, URL and key=value credentials, claim secrets, e-mails, IBANs and phone numbers.
5. After the run (human): `disable` and `rotate`.

### After each mirror

The weekly mirror replaces the database: audit orgs, accounts, window and
broker key are gone (fail closed). Before the next run: `provision`, then reinstall the key from the secret
manager with `rotate-broker-key --key-stdin`, so the routine environment stays unchanged.

### Key rotation

Rotate the broker key after a suspected leak, when someone with access leaves, and at least quarterly:
`rotate-broker-key`, update `AUDIT_BROKER_KEY` in the secret manager and the routine environment, `disable`.

## Monitoring

The backend logs structured events (JSON, field `event`):

| Event | Level | Meaning |
| --- | --- | --- |
| `audit.token_issued` | info | token issued (`persona`, `org_slug` for org personas) |
| `audit.tokens_revoked` | info | revoke endpoint called |
| `audit.access_denied` | warning | broker refused; `reason` is the error code |
| `audit.broker_lockout` | error | 10 wrong keys from one IP (`client_ip`), audit tokens revoked |
| `audit.action_forbidden` | warning | audit token used for a forbidden write |
| `audit.password_login_refused` | warning | password login attempt into an audit account |

Alert on `audit.access_denied` with reason `audit.window_closed` (access outside the window) or
`audit.broker_key_invalid`, and on every `audit.broker_lockout`, `audit.action_forbidden` and
`audit.password_login_refused`. An IP allowlist is not used: routine runs come from changing cloud IPs.
