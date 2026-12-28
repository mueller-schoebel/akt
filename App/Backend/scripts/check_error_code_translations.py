#!/usr/bin/env python3
"""Check that every backend error_code has a frontend translation, and vice versa.

The backend raises domain errors with a dot-namespaced `error_code` (e.g.
`item.locked_after_draw`); the frontend's `translateApiError` resolves them
via `t(f"errors.{error.errorCode}")`. This script keeps the two in sync:

- "Missing": a backend error_code with no `errors.<code>` translation —
  that error would silently fall back to a generic message.
- "Unused": an `errors.<domain>.<reason>` translation with no backend code
  that raises it — dead entry.

The handful of bare top-level `errors.*` entries (errors.not_found,
errors.unauthorized, etc.) are generic HTTP-status fallbacks referenced
directly by literal t() calls in errorMessages.ts, not by a backend
error_code — deliberately excluded here (covered by check-i18n-keys.js
instead).

Usage: python3 scripts/check_error_code_translations.py
"""

import json
import re
import sys
from pathlib import Path

BACKEND_APP_DIR = Path(__file__).parent.parent / "app"
_APP_DIR = Path(__file__).parent.parent.parent
# Both frontends translate backend error_codes independently — App/CustomerPWA
# is its own package with its own i18n surface (see .agents/AGENTS.md), not a
# subset of App/Frontend's. A code only ever raised to one of them (e.g. a
# customer_account/customer_portal endpoint CustomerPWA alone calls) is
# "missing" only if it's absent from *both* locale files.
FRONTEND_LOCALE_FILES = [
    _APP_DIR / "Frontend" / "src" / "shared" / "i18n" / "locales" / "shared.de.json",
    # The PWA keeps its errors.* subtree in its own namespace file (merged into the
    # translation resources in App/CustomerPWA/src/i18n/i18n.ts).
    _APP_DIR / "CustomerPWA" / "src" / "i18n" / "locales" / "errors.de.json",
]

CODE_PATTERN = re.compile(r'\b(?:error_code|code)\s*=\s*"([a-z_]+(?:\.[a-z_]+)+)"')
# errors.py's internal _domain_error_response(error, "<code>", status) helper
# passes the code positionally, not as an error_code=/code= keyword — a
# second, narrower pattern for that one specific call shape.
DOMAIN_ERROR_RESPONSE_PATTERN = re.compile(
    r'_domain_error_response\(\s*error,\s*"([a-z_]+(?:\.[a-z_]+)+)"'
)

# contact_self_service.py builds one error_code per required field with an
# f-string (`f"contact_change.{field}_required"`), which CODE_PATTERN can't
# see — it only matches string literals, not interpolation. List the
# concrete codes that expression actually produces so they still count as
# covered instead of silently invisible to this check on both sides.
DYNAMIC_BACKEND_CODES = {
    "contact_change.first_name_required",
    "contact_change.last_name_required",
    "contact_change.street_required",
    "contact_change.city_required",
    "contact_change.postal_code_required",
}


def collect_backend_codes() -> set[str]:
    """Scan all non-test backend Python source for error_code/code literals."""
    codes: set[str] = set()
    for path in BACKEND_APP_DIR.rglob("*.py"):
        name = path.name
        if name.startswith("test_") or name == "conftest.py" or name.endswith("_test.py"):
            continue
        content = path.read_text(encoding="utf-8")
        codes.update(CODE_PATTERN.findall(content))
        codes.update(DOMAIN_ERROR_RESPONSE_PATTERN.findall(content))
    codes |= DYNAMIC_BACKEND_CODES
    return codes


def flatten_keys(obj: dict, prefix: str = "") -> set[str]:
    """Flatten a nested dict into dot-path leaf keys."""
    keys: set[str] = set()
    for key, value in obj.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys |= flatten_keys(value, path)
        else:
            keys.add(path)
    return keys


def collect_frontend_dotted_error_keys() -> set[str]:
    """Flatten every frontend locale file's errors.* subtree into dotted (domain.reason) entries."""
    keys: set[str] = set()
    for locale_file in FRONTEND_LOCALE_FILES:
        data = json.loads(locale_file.read_text(encoding="utf-8"))
        error_keys = flatten_keys(data.get("errors", {}), "errors")
        keys |= {key[len("errors."):] for key in error_keys if key.count(".") >= 2}
    return keys


def main() -> int:
    backend_codes = collect_backend_codes()
    frontend_codes = collect_frontend_dotted_error_keys()

    missing = sorted(backend_codes - frontend_codes)
    unused = sorted(frontend_codes - backend_codes)

    if not missing and not unused:
        print("✅ No missing or unused error_code translations.")
        return 0

    if missing:
        print(f"\n❌ Missing translations (backend raises, no frontend translation) — {len(missing)}:")
        for code in missing:
            print(f"  {code}")
    if unused:
        print(f"\n❌ Unused translations (frontend has it, no backend code raises it) — {len(unused)}:")
        for code in unused:
            print(f"  {code}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
