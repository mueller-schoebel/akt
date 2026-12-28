# Design: HAP-48 — QR Code Image in the Print Export + In-App Scanner

**Date**: 2026-09-15
**Ticket**: HAP-48 (linked: [HAP-22](2026-08-24-hap22-account-mode-design.md) AC #2, [HAP-25](../fulfillment/2026-08-24-hap25-print-shop-export-design.md))

## Problem

- HAP-25's print-shop export only held the claim URL as text — nothing a printer can scan.
- HAP-22 AC #2 ("QR scan fills both fields automatically") only worked via the phone's stock camera opening the printed deep link. From inside the installed PWA there was no way to scan or even type a ticket code: `ClaimScreen` needs the secret already in its URL.

## Solution

### Print export (backend)

`export/domain/qr_image.py` renders a PNG QR code (`qrcode[pil]`) per row, anchored in the `QR-Code` column of the print-shop sheet. The encoded URL is unchanged and stays in its own text column as a human-readable fallback:

```
{PUBLIC_APP_BASE_URL}/kunde/{org_slug}/claim/{claim_secret}?number={number}
```

### In-app scanner (CustomerPWA)

New route `/kunde/:orgSlug/claim` (`ClaimScanScreen`), linked from *Meine Preise* and *Konto*:

- **Camera scan** (`QrScanner` → `useQrScanner` → `createQrDecoder`) or **manual entry** (a pasted URL or a bare secret, plus an optional number).
- On a recognized code it navigates to `ClaimScreen`'s existing deep link. `ClaimScreen` then claims automatically when `?number=` is present and is otherwise unchanged.
- Logged-out visitors get the usual register/login links with `redirect=/kunde/<org>/claim`.

## Decisions

- **Decoder**: the native `BarcodeDetector` where available (Chrome/Android). Otherwise `jsqr`, loaded via `import()` as its own chunk (~47 kB gzip), because iOS Safari and Firefox lack `BarcodeDetector`. `jsqr` needs no worker and no `eval`, so it runs under nginx's `script-src 'self'` CSP without changes.
- **Throttling**: one decode attempt per ~125 ms, with frames downscaled to at most 640 px wide for the fallback.
- **Camera lifecycle**: every camera track is stopped when a code is accepted, when the visitor cancels, and on unmount.
- **HTTPS required**: `navigator.mediaDevices` is undefined outside a secure context. The scanner then reports "unsupported" and the manual form stays available.
- **Scanned content is untrusted**: `parseClaimQrPayload` extracts only `org_slug`, a UUID-shaped secret and a positive integer number. The screen rebuilds an internal path from those parts (`buildClaimPath`) and never navigates to the raw scanned URL, which rules out an open redirect or `javascript:` URL. The origin is ignored and only the path's `/kunde/<slug>/claim/<secret>` suffix is matched, because `PUBLIC_APP_BASE_URL` differs per environment and may carry a path prefix.
- **Org from the QR code wins**: a code for another org navigates to that org's claim page, matching HAP-22's rule that the org comes from the link.

## Tests

- Unit: `parseClaimQrPayload.test.ts`, `useQrScanner.test.ts` (fake `getUserMedia` and `BarcodeDetector`), `ClaimScanScreen.test.tsx`.
- E2E: `ClaimScanScreen/e2e/claim-scan.spec.ts` drives manual entry through to the server-validated claim. A fake camera feed was left out on purpose because it is too flaky across CI browsers; the unit tests cover the camera path.
- Backend: `qr_image_test.py`, and the print-shop tests in `export/domain/services_test.py`.
