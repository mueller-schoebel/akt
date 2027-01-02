#!/usr/bin/env python3
"""Fail when tests, fixtures or seeds use an e-mail domain that is not reserved.

Allowed: example.com, example.org, example.net (and their subdomains) and the
top-level domains .example, .test, .invalid and .localhost (RFC 2606). Everything
else can belong to a real third party.

Note that the backend's e-mail validator rejects .test, .invalid and .localhost:
use example.com for addresses that go through it.

Usage: python3 scripts/ci/check_test_email_domains.py
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Which tracked files count as test data.
TEST_DATA = re.compile(
    r"(_test\.py|\.(test|spec)\.[jt]sx?|\.sql)$|(^|/)(e2e|tests?|__tests__|__mocks__|mocks)/"
    r"|(fixture|seed|mock|testdata|conftest)[^/]*\.(py|[jt]sx?|json|csv)$",
    re.IGNORECASE,
)
# "@domain" after a local part, also when that part is a template ({x}, ${x}, ***).
ADDRESS = re.compile(r"(?<=[\w}*+-])@((?:[\w-]+\.)+[^\W\d_]{2,})")
# Credentials in a URL (https://user:secret@host) are not e-mail addresses.
URL_USERINFO = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s/'\"]*@", re.IGNORECASE)
RESERVED = re.compile(r"(^|\.)(example\.(com|org|net)|example|test|invalid|localhost)$")
# (file, domain) pairs that are not test data despite matching.
EXCEPTIONS = {
    # Commit trailer the hook test expects.
    (".claude/hooks/pretooluse_guard_test.py", "anthropic.com"),
}


def unreserved_domains(line: str) -> list[str]:
    """Return the domains of all e-mail addresses in ``line`` that are not reserved."""
    found = ADDRESS.findall(URL_USERINFO.sub("", line))
    return [domain for domain in found if not RESERVED.search(domain.lower())]


def violations(root: Path, files: list[str]) -> list[str]:
    """Return one ``file:line: domain`` entry per finding in the test data files."""
    result = []
    for name in files:
        path = root / name
        if not TEST_DATA.search(name) or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            result += [
                f"{name}:{number}: {domain}"
                for domain in unreserved_domains(line)
                if (name, domain) not in EXCEPTIONS
            ]
    return result


def main() -> int:
    """Check all tracked files of the repository."""
    listing = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=True
    )
    found = violations(ROOT, [name for name in listing.stdout.split("\0") if name])
    if not found:
        return 0
    print("\n".join(found))
    print(
        f"\n{len(found)} address(es) with a non-reserved domain. Use example.com instead."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
