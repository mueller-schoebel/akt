# Feature Rollout per Organization

How a new feature reaches real organizations: first a trial, then single pilot organizations, then everybody. Decided by the maintainer on 2026-12-29 ([#48](https://github.com/mueller-schoebel/akt/issues/48)): pilot with single organizations first, then roll out broadly, with a switch per organization.

Values marked **(proposal)** are to be confirmed by the maintainer.

## The switches

| Feature | Switch per organization | Global switch | Value without any setting | Enforced in |
| --- | --- | --- | --- | --- |
| Customer PWA | `organizations.pwa_enabled` (on/off) | none | off for new organizations | `resolve_public_org`, `require_pwa_enabled`, daily push job |
| Excel import of donors and prizes | `app_settings` row `xlsx_import_enabled:<organization id>` (on/off, no row = follow the global switch) | `app_settings` row `xlsx_import_enabled` | off | `donator_import/api/routes.py` |
| Demo organization | none: the switch decides whether a demo organization may exist at all | `demo_feature_enabled` and `DEMO_ENABLED` | see [Demo Org](../../../specs/platform/demo-org.md) | `demo_feature.py` |

Super Admins change all of them in the organization list: the columns "PWA" and "Excel import" per organization, the settings bar above the list for the global switches. The backend enforces them; hiding a button in the frontend is only convenience. Every change per organization is logged as `audit.super_admin_org_action` with the old and the new value. Changes of a global switch write no such audit event.

The value for an organization is its own setting if there is one, otherwise the global value. So during a pilot the global switch stays off and the pilot organizations are set to "On".

## Starting point of the customer PWA

The migration that introduced `pwa_enabled` switched the PWA **on** for every organization that existed then, because all of them could already use it. Only organizations created later start with "off". So before the pilot starts, check the "PWA" column in the organization list. The maintainer decides which organizations stay on as pilots and whether the others are switched off. A deploy never changes this.

## Stages

| Stage | Who has the feature | Exit criteria |
| --- | --- | --- |
| 1. Trial | Demo organization, or an internal test organization | The feature's test protocol passed completely; no open P0 or P1 bug **(proposal)** |
| 2. Pilot | 2 to 3 organizations that agreed to take part **(proposal)** | Minimum number of successful uses reached (below); at least 14 days in use; no open P0 or P1 bug; each pilot organization was asked for feedback **(proposal for all three)** |
| 3. All | Every organization | One full season without a rollback **(proposal)**; then the flag is removed |

**Trial in the demo or in a test organization?** The demo organization works for the customer PWA. It does not work for the Excel import, because imports are not on the demo allowlist; use an internal test organization there. The demo organization is deleted after about an hour together with its usage data, so this stage is judged by the test protocol and not by counting uses.

**Minimum number of successful uses** before stage 3:

| Feature | What counts as a successful use | Minimum | Where to read it |
| --- | --- | --- | --- |
| Customer PWA | A customer account that claimed a winning number of the pilot organization | 30 in total, at least 10 per pilot organization **(proposal)** | Rows in `customer_account_org_link` per `organization_id` with `first_claimed_at` since the start of the pilot. An account counts once per organization; deleted accounts drop out |
| Excel import | A completed import (`POST /api/donators/import/commit` answered 200) | 3 in total, from at least 2 organizations **(proposal)** | Not stored yet: ask the pilot organizations. A usage event would close this gap |

A new feature defines its own line in this table before the pilot starts.

**Who decides:** the maintainer decides each step to the next stage, based on the criteria, and notes the decision in the feature's issue. Meeting the criteria never switches anything on by itself. Any Super Admin may roll back at once without asking first **(proposal)**.

## Moving to "all"

- **Feature with a global switch (Excel import):** turn the global switch on, then set the pilot organizations back to "Default". Otherwise their "On" stays in force and the global switch no longer turns the feature off for them.
- **Customer PWA:** there is no global switch. Turn it on for each organization. New organizations still start with the PWA off until the default of `pwa_enabled` is changed or the flag is removed.

## Rollback and data

1. Turn the feature off: for one organization in its row; for everybody with the global switch **and** for each organization set to "On". It takes effect with the next request to the backend, no deploy is needed.
2. Note the reason in the feature's issue and tell the affected organizations.
3. The feature goes back to the stage before. The count of successful uses starts again after the fix **(proposal)**.

Turning a flag off never deletes data:

| Feature | After switching off | Data that stays |
| --- | --- | --- |
| Customer PWA | The public pages of the organization and its ticket QR codes and print-shop exports answer `organization.pwa_disabled`; printed QR codes lead to that message. Customers can still sign in and see the prizes of their other organizations. The daily push job sends nothing for the organization. Customers can still delete their own data in this organization: on the account page `/kunde/<slug>/konto`. They need a direct link to it while the PWA is off, because the organization switcher no longer lists the organization. The account export (`export-me`) still covers the organization. If a customer asks for deletion by mail, the organizer verifies the requester's identity and deletes the customer in the customer list; a customer with winning numbers of a year that was already drawn is anonymized instead. For a copy of the data see [data subject requests](../../../ops/security/data-subject-requests.md) | Accounts, claimed numbers, delivery preferences, push subscriptions. Visible again after switching on. Retention periods keep running |
| Excel import | The button disappears, preview and commit answer `import.feature_disabled` | Imported donors and prizes are ordinary records. Wrong ones are corrected or deleted by hand; there is no undo for an import |

Data is deleted only on a separate decision, on request of the person or the organization, or by the normal [retention run](../../../ops/security/scheduled-retention.md). When an organization is permanently deleted, its flag settings are deleted with it.

## Life cycle of a flag

1. **Create** it only for a feature that is piloted. Create the issue that will remove it at the same time and link it. The value without any setting is "off", so a deploy changes nothing.
2. **Use** it during the stages above. A flag is a rollout tool, not a permanent product option. If organizations should be able to choose, build an organization setting.
3. **Remove** it after stage 3: delete the check, the switch, the translations and the stored rows in one pull request, at the latest before the next season starts **(proposal)**. If the feature is dropped instead, remove the feature together with the flag.

### Adding a flag that organizations can override

1. Add the key and its default to `ORG_FLAG_DEFAULTS` in `app/features/membership/organization/domain/org_feature_flag.py`, and check it with `OrgFeatureFlag.is_enabled` in every route of the feature.
2. Add a route in `org_feature_flag_routes.py` with an audit action. The path parameter must be called `organization_id`.
3. Add the key to `APP_SETTINGS_ALLOWLIST` and `APP_SETTINGS_ORG_OVERRIDE_FLAGS` in `app/core/anonymize/config.py` and to the [PII inventory](../../../ops/security/pii-inventory/public-schema.md). Otherwise the next anonymization run aborts.
4. Add the control to the organization list (table and mobile card), the texts in German and English, and a line in the tables above.
