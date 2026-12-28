# Dependency Licence Gate

The licence gate checks every third-party dependency against an allowlist. It runs as the `license-gate` job in `.github/workflows/security-scans.yml` on pull requests to `dev` and `main`, on pushes to `main`, and on the weekly schedule. Tracking issue: #1154.

## Why

The project is licensed under PolyForm Noncommercial 1.0.0 (see [Licensing Strategy](../../../strategy/licensing.md)). Copyleft dependencies (GPL, AGPL, LGPL) and dependencies with unknown licences could impose obligations that conflict with that licence, so they must not enter the code unnoticed.

## What it checks

| Verdict | Examples | Result |
| --- | --- | --- |
| allowed | MIT, MIT-0, MIT-CMU (Pillow), BSD-2-Clause, BSD-3-Clause, ISC, Apache-2.0, 0BSD, Unlicense, CC0-1.0, Python-2.0, PSF-2.0, BlueOak-1.0.0, OFL-1.1 (font licence) | ok |
| conditional | MPL-2.0 (unmodified use only), CC-BY-4.0 (data dependencies only), generic `BSD` (no clause count in metadata) | warning in the job summary |
| denied | GPL-*, AGPL-*, LGPL-*, "GNU Library or Lesser General Public License" | error, job fails (LGPL only via a per-package exception, see below) |
| unknown | no licence, `UNKNOWN`, `UNLICENSED`, free text that is not in the policy (e.g. `Artistic-2.0`, `CC-BY-3.0`, `FSL-1.1-Apache-2.0`) | error, job fails |

Expressions are evaluated as SPDX-like expressions: `OR` takes the most favourable branch, `AND` and `;` (several metadata sources reported for one package) require every part to pass. The project's own packages (`adventskalender-tombola`, `frontend`, `customer-pwa`) are excluded.

## Files

- `scripts/licenses/check_licenses.py`: the gate (Python standard library only). Reads the tool output, prints one line per finding, appends a Markdown summary with `--summary`, exits 1 on errors and 2 on bad input.
- `scripts/licenses/license_policy.json`: allowlist, conditional licences, alias table, own packages and exceptions. Changes here change what CI accepts and need review.
- `scripts/licenses/check_licenses_test.py`: unit tests (`python3 -m unittest scripts/licenses/check_licenses_test.py`).

The data comes from two tools that run only in CI or when you reproduce the check locally:

- Backend: `pip-licenses --format=json` in an environment installed from the hash-locked `App/Backend/requirements.txt`.
- Frontend and customer PWA (npm workspace): `npx license-checker-rseidelsohn@4.4.2 --start . --json`, run after `npm ci` at the repository root.

## Reproducing the check locally

```bash
# Backend (in a venv with the runtime requirements; do not install into the main checkout)
python3 -m venv /tmp/license-venv   # use a scratch directory of your own
/tmp/license-venv/bin/pip install --require-hashes -r App/Backend/requirements.txt
/tmp/license-venv/bin/pip install pip-licenses==6.0.2
/tmp/license-venv/bin/pip-licenses --format=json --output-file pip-licenses.json

# npm workspace (after npm ci at the root)
npx --yes license-checker-rseidelsohn@4.4.2 --start . --json --out license-checker.json

python3 scripts/licenses/check_licenses.py --python pip-licenses.json --npm license-checker.json
```

## Findings and exceptions

A finding is **reported, not silenced**. The gate does not get a green result by adding packages to the allowlist without a decision. Exceptions are **per package, never per licence class**: an exception applies to one `ecosystem` + `name` + licence string, so a different package under the same licence still fails. Every exception in `license_policy.json` needs:

- `ecosystem`, `name` and the licence string exactly as the tool reports it,
- a `reason` that says why the licence is acceptable for this use and who reviewed it,
- a `reviewed` date (`YYYY-MM-DD`), the day of the review.

An entry with an empty reason, or a missing or malformed review date, makes the gate exit with code 2 (configuration error). Dev-only licences (`Artistic-2.0`, `CC-BY-3.0`) are excepted per package with a reason that names the dev dependency; they are not allowlisted as a class.

### LGPL exceptions: re-assess on change

The LGPL packages `psycopg`, `psycopg-binary`, `psycopg2-binary` and `clamd` are excepted because they are used unmodified and loaded dynamically at runtime, with no linking or modification by this project. **Re-assess the exception** (new review date, or remove it) if any of these change:

- the library is modified, or patched in the build,
- the library is statically linked or bundled into a single binary,
- the dependency becomes a different package or licence version.

## Known findings and their state

State after the review of #1154 (2026-12-27), against the policy file:

| Package | Licence as reported | State |
| --- | --- | --- |
| `Pillow` (python) | MIT-CMU | allowlisted |
| `@fontsource/inter`, `@fontsource/space-grotesk` (npm, runtime) | OFL-1.1 | allowlisted (font licence) |
| `psycopg`, `psycopg-binary` | LGPL-3.0-only | per-package exception (see above) |
| `psycopg2-binary` | LGPL with exceptions | per-package exception |
| `clamd` | LGPL | per-package exception |
| `qrcode` | `BSD; BSD License; Other/Proprietary License` | per-package exception: the upstream LICENSE shipped in the package is BSD-3-Clause (checked 2026-12-27); forked parts are MIT-licensed and attributed in the same file |
| `npm` (npm CLI) | Artistic-2.0 | per-package exception, dev dependency only |
| `spdx-exceptions` | CC-BY-3.0 | per-package exception, dev dependency only |
| `sentry` (npm, Sentry CLI 0.50.0, dev dependency) | `Apache*` (package.json: `FSL-1.1-Apache-2.0`) | per-package exception, dev tool only, maintainer decision (see below) |

### Decided: `sentry` (FSL-1.1-Apache-2.0), exception

The package metadata and `LICENSE.md` name the Functional Source License 1.1 with an Apache-2.0 future licence, not Apache-2.0. The license-checker reports the licence as `Apache*`, so the exception is keyed on that string. FSL is source-available: it forbids a "Competing Use" (a product that substitutes for or offers similar functionality to Sentry's own product). It converts to Apache-2.0 two years after each version's release.

Maintainer decision on #1154 (2026-12-27): accepted as a per-package dev tool exception. Reasons: `sentry` is a dev dependency (lockfile `dev: true`) and is not shipped in the application; the project's use is not a Competing Use; the licence converts to Apache-2.0 after two years. Re-assess if the package becomes a runtime dependency, or if the project starts offering a product that competes with Sentry.

## Related

- [Automated checks](automated-checks.md): the other GitHub Actions security gates.
- [Dependency pinning](dependency-pinning.md): how the hash-locked backend requirements are produced.
