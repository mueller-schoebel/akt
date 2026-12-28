# Design: Admin "Lose & QR-Codes" Tab — View and Download Ticket QR Codes

**Date**: 2026-09-15
**Related**: [HAP-25](2026-08-24-hap25-print-shop-export-design.md) (print-shop export), [HAP-48](../calendar-access/2026-09-15-hap48-qr-scanner-design.md) (QR image + in-app scanner)
**Scope**: Mainline admin (App/Frontend + backend), not the PP team's `pwa` paths.

## Problem

Every `WinningNumber` gets a `claim_secret` when it's created, and the backend could already render QR codes. The admin UI, though, offered no access to any of it:

- no view of **blank** (unassigned) tickets — the customer list only shows assigned numbers,
- no button for the print-shop Excel export,
- no button for bulk-generating blank tickets.

## Solution

Customer management (`CustomerManagementScreen`) now has two tabs: **Kundenverwaltung** (unchanged) and **Lose & QR-Codes** (`TicketList`, built on `EntityList`).

| UI element | Backend | Permission |
|---|---|---|
| Ticket list (year, number search, status filter all/blank/assigned, sort) | `GET /api/customers/winning-numbers` | `customers:write` |
| QR preview in a modal; PNG/SVG download per ticket | `GET /api/customers/winning-numbers/<id>/qr?format=png\|svg[&download=0]` | `customers:write` |
| "Leere Lose generieren" | `POST /api/customers/winning-numbers/bulk` (existing) | `customers` |
| "Druckerei-Export (Excel)" | `GET /api/exports/print-shop/<year>` (existing) | `reports` + `customers:write` |
| "Alle QR-Codes (ZIP)" | `GET /api/exports/print-shop/<year>/qr-zip` → `los_<year>_<number>.png` | `reports` + `customers:write` |

## Decisions

- **Claim secrets need write access.** The ticket list (claim URLs) and the QR endpoint are GETs but require `customers:write` (`feature_permission_required("customers", level="write")`): the secret lets its holder claim a blank ticket in the CustomerPWA, which is a write capability. A `customers:read` user sees a note instead of the tab content. `WinningNumber.to_dict()` no longer carries the plaintext `claim_secret`, so read-level customer/winning-number GETs don't leak it either. The print-shop Excel and QR ZIP hand out every secret of a year at once, so they need `customers:write` on top of `reports` (two stacked `feature_permission_required` decorators; `reports` is checked first). All of these responses — ticket list, QR endpoint, print-shop Excel and QR ZIP — carry `Cache-Control: private, no-store`, set through one helper (`app/core/shared/utils/http_cache.py`: `no_store(response)` for `send_file` responses, `NO_STORE_HEADERS` for the list's `(body, status, headers)` tuple). The ticket list only got the header with AT-372; before that it returned claim URLs without it.
- **The backend is the only source of QR codes.** `export/domain/claim_url.py` (`build_claim_url`, `require_public_base_url`) and `export/domain/qr_image.py` (`render_qr_png_bytes`, `render_qr_svg_bytes`, `render_qr_image`) serve the Excel export, the single-ticket downloads, the ZIP, and the preview alike. The frontend never renders QR codes itself, so a preview can't drift from what gets printed or from the URL shape the CustomerPWA parses.
- **Base-URL guard:** the QR, ZIP and Excel endpoints refuse an unset or `localhost` `PUBLIC_APP_BASE_URL` outside DEBUG/TESTING (`export.public_base_url_not_configured`). The list endpoint deliberately doesn't, so admins can still see their tickets while the URL is misconfigured.
- **No delete in the ticket tab:** a ticket's QR code may already be printed, and deleting the row would permanently break it (see the cascade risk noted in the HAP-25 design).
- **Authenticated downloads:** the preview is loaded as a Blob through `apiService.getBlob` (JWT plus token refresh) and shown via an object URL. The response interceptor parses JSON error bodies of blob requests so `translateApiError` still gets the `error_code`.
- **Caching:** every response that carries a claim secret (ticket list, QR image, print-shop Excel, QR ZIP) sends `Cache-Control: private, no-store`.
- **No files on disk:** the print-shop Excel and the QR ZIP are built in memory and streamed (AT-372). The Excel used to be written to the shared `instance/exports/` directory as `tombola_<year>_druckerei.xlsx` and sent by path, so a concurrent export of another organization for the same year could overwrite it and hand out the other org's secrets. The draw sheets (`/api/exports/draws/...`, including the Versandliste with winner addresses) follow the same in-memory pattern.

## Tests

- Backend: `claim_url_test.py`, `qr_image_test.py`, `winning_number_ticket_routes_test.py`, and the ZIP tests in `export/api/routes_test.py`.
- Frontend: `TicketList.test.tsx` (list, status filter, preview, translated download error, bulk generation, `reports` gating), `apiService.test.ts`, `fileDownload.test.ts`, `CustomerManagementScreen.test.tsx`.

## PWA-disabled lock (AT-235)

An organization's `pwa_enabled` flag (set only by a Super Admin) used to gate just the customer portal. The admin ticket features now honor it too, so no QR code or print-shop export leads to a disabled portal:

- **Backend:** `require_pwa_enabled()` (`organization/domain/current_organization.py`) raises `PermissionError` (403, `error_code="organization.pwa_disabled"`) on the QR endpoint (`GET /api/customers/winning-numbers/<id>/qr`), bulk generation (`POST /api/customers/winning-numbers/bulk`), the print-shop Excel and the QR ZIP. The ticket list, single-customer winning-number assignment and all existing data stay untouched.
- **Frontend:** auth responses (login, register, profile, demo start) carry `user.pwa_enabled`, readable by every org user (not only Super Admins). With an explicit `false`, the "Lose & QR-Codes" tab shows a note ("PWA für diese Organisation nicht aktiviert ...") instead of `TicketList`. An absent value (stale cached session) leaves the tab usable; the backend still enforces the flag and `translateApiError` shows `errors.organization.pwa_disabled`.
- **Why bulk generation is blocked:** blank tickets exist to be printed with a claim QR code. Classic paper flow (assigning numbers to customers, draw, reports) is independent of the PWA and keeps working.
