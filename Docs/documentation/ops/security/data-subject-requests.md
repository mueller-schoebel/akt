# Data subject access requests (Art. 15 / Art. 20 GDPR)

Manual process for answering a request from a customer or donor for a copy of their personal data. The tool is the admin-side **"Export personal data (GDPR)"** row action (AT-207). The channel on which people send the request (mail to the organizer, later perhaps PWA self-service) is an open decision of the Verein; this process and the export do not depend on it.

## Who does what

| Step | Who |
| --- | --- |
| Receive the request, verify the requester's identity | Organizer of the Verein (the controller) |
| Run the export | A user of that organization with the `customers` feature (customer export) or the `donors` feature (donor export); org admins always have both |
| Send the file to the data subject | Organizer, over a secure channel |
| Customers with a Customer PWA account | May alternatively use `GET /api/public/customer-portal/account/export-me`; a Super-Admin can export an account across organizations via `GET /api/admin/customer-accounts/<id>/export` |

## Procedure

1. Confirm the requester's identity before exporting anything (e.g. reply to the address stored on the record, ask for details only the person knows). Do not export on the strength of an unverified mail.
2. Find the person in the customer list or the donor list (search by name or email).
3. Click the download icon in the row actions, read the confirmation, and confirm. The browser saves a JSON file named `customer_<id>_export_<date>.json` or `donor_<id>_export_<date>.json`. The filename deliberately contains only the technical id.
4. Check the internal notes and the superseded draw assignments of the person; where disclosure is required, provide that data separately.
5. Send the file to the verified requester, not to third parties. Delete your local copy afterwards.
6. Answer within one month of receiving the request (Art. 12 GDPR).
7. Note the request date, who verified identity, and the date of the answer in the Verein's own records. The export itself leaves an audit log line.

## What the export contains

- **Customer**: master data (name, email, phone, address, preferred delivery method, timestamps), a pending self-service contact change, all winning numbers (every year), all valid draw assignments for those numbers (item name, draw date, status, delivery method, address snapshot, pending change request), and facts about a linked PWA login (email, name, notification settings, push consent timestamps and device description).
- **Donor**: master data (name, address, phone, email, website, notes, timestamps), whether a logo is stored, and every donated item with year, quantity, value, raffle days and notes. The list `single_day_draws` names the draws that put all prizes of the donor on one day.
- **Customer PWA account** (`export-me` and the Super-Admin export): the login (email, name, notification settings, timestamps), the push subscriptions (device description, consent timestamps), and for every organization that has a customer record for the account the same customer data as above: master data, winning numbers and draw assignments. Both exports take their columns from the same schema. It is returned as a JSON response without the envelope of the customer export.

Timestamps are in UTC and carry their offset.

The authoritative list of personal columns is the [PII inventory](pii-inventory/README.md). The export schema for all exports lives in `person_export_schema.py`; a test fails when a column of an exported table is neither exported nor explicitly excluded, so a new column forces a decision.

## What is not included

- Passwords/hashes, claim secrets and their hashes, push endpoints and encryption keys (secrets, not the person's data).
- Internal notes of the organizer on a customer and on the customer's prizes. This applies to the customer export and to both account exports.
- Prizes from a draw that was later repeated. Only the assignments of each year's current draw are valid and exported. The superseded draw assignments stay stored, including address snapshot, change request and delivery method, but are not in the export.
- A donor's uploaded logo file (only the fact that one exists). Hand it over separately on request.
- Data in database backups, server logs and the audit log. These are covered by the retention periods in the backup and operations documentation and are not searched per person.
- Data of other people that merely appears in free-text notes. The donor export contains the notes on the donor and on the donated items: read them before sending.
- Data held by other organizations on the platform; the customer and donor exports only cover the organization of the logged-in user. The account export covers every organization that has a customer record for the account. If one of them cannot be read, the export fails with a conflict (409) instead of leaving it out; repeat it later.

## Limits and logging

- The endpoints are rate limited to 10 requests per minute per client.
- Each export writes one structured log event `export.created` (`export_type=person`) with actor id, organization id, subject type, subject id, record count and client IP (no names, no contact data; #1084). The self-service and super-admin account exports write the same event (`customer_account_self`, `customer_account_admin`).
