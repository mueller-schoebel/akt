#!/usr/bin/env python3
"""Credential-free smoke check of a running environment (issue #879).

Without logging in it checks: the health endpoint, the frontend pages, the service
worker and its cache header, the security headers, and (optional) that the audit
token broker is switched off. Stdlib only (urllib). Prints one table row per check;
exit code 1 when any check is FEHLT. HINWEIS rows never fail the run.

Usage:
    python3 scripts/release/smoke_check.py --base-url https://akt.example.com \\
        --expect-hsts --expect-hardening --expect-no-audit-broker --expect-version 3.9.0

Hinweis: Die Testumgebung läuft hinter einem Nginx Proxy Manager statt Caddy. Dort
fehlen HSTS und die API-Header, und die Kundenseite (PWA) setzt nur CSP. Deshalb
--expect-hsts, --expect-hardening und --expect-no-audit-broker nur für Prod verwenden;
auf Test ist der Broker aktiv und antwortet ohne Schlüssel mit 401.
"""

from __future__ import annotations

import argparse
import http.client
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

OK, FAIL, HINT = "OK", "FEHLT", "HINWEIS"
TIMEOUT_SECONDS = 15
PAGES = ("/", "/kunde/")
SERVICE_WORKER = "/sw.js"
HEALTH_PATH = "/api/health"
BROKER_PATH = "/api/audit/token"
REFERRER_POLICY = "strict-origin-when-cross-origin"
MAX_ASSETS = 24
EPILOG = (
    "Hinweis: Die Testumgebung läuft hinter einem Nginx Proxy Manager statt Caddy. Dort fehlen HSTS "
    "und die API-Header, und die Kundenseite (PWA) setzt nur CSP. --expect-hsts, "
    "--expect-hardening und --expect-no-audit-broker deshalb nur für Prod verwenden; auf Test kann der Broker aktiv sein "
    "und antwortet ohne Schlüssel mit 401."
)
# A product token with a version (`nginx/1.27.5`, `BaseHTTP/0.6`): F-12, #1013.
SERVER_VERSION_RE = re.compile(r"/\s*\d")
ASSET_RE = re.compile(r'(?:src|href)="([^"]+\.js)"')


@dataclass
class Row:
    """One line of the result table."""

    check: str
    status: str
    detail: str


@dataclass
class Response:
    """Status, headers and body of one request; ``status`` is None when no answer came."""

    status: int | None
    headers: Any
    body: bytes
    error: str = ""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Report 3xx answers as they are: a redirect is not the page we asked for."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def fetch(url: str, method: str = "GET") -> Response:
    """Request ``url`` without credentials; HTTP error answers are returned, not raised."""
    request = urllib.request.Request(
        url, method=method, headers={"User-Agent": "release-smoke-check"}
    )
    try:
        with _OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
            return Response(response.status, response.headers, response.read())
    except urllib.error.HTTPError as err:
        return Response(err.code, err.headers, err.read())
    except (
        urllib.error.URLError,
        http.client.HTTPException,
        OSError,
        ValueError,
    ) as err:
        return Response(None, {}, b"", error=str(getattr(err, "reason", err)))


def _describe(resp: Response, extra: str = "") -> str:
    if resp.status is None:
        return f"nicht erreichbar: {resp.error}"
    return f"HTTP {resp.status}{'; ' + extra if extra else ''}"


def _json_status(body: bytes) -> str | None:
    try:
        value = json.loads(body.decode("utf-8", errors="replace")).get("status")
    except (ValueError, AttributeError):
        return None
    return value if isinstance(value, str) else None


def health_row(resp: Response) -> Row:
    """The health endpoint must answer 200 and report ``status == "healthy"`` exactly."""
    status = _json_status(resp.body)
    ok = resp.status == 200 and status == "healthy"
    return Row(
        f"API-Health {HEALTH_PATH}",
        OK if ok else FAIL,
        _describe(resp, f"status={status}"),
    )


def status_row(label: str, resp: Response) -> Row:
    return Row(label, OK if resp.status == 200 else FAIL, _describe(resp))


HSTS_MIN_MAX_AGE = 31536000


def hsts_ok(headers: Any) -> bool:
    """Whether exactly one HSTS header has ``max-age >= 1 year`` and a bare ``includeSubDomains``.

    Directives are split on ``;`` and compared case-insensitively (RFC 6797 6.1).
    Several HSTS headers count as wrong: browsers apply only the first one.
    """
    get_all = getattr(headers, "get_all", None)
    values = get_all("Strict-Transport-Security") if get_all else None
    if values is None:
        single = headers.get("Strict-Transport-Security")
        values = [single] if single is not None else []
    if len(values) != 1:
        return False
    directives: dict[str, str | None] = {}
    for part in values[0].split(";"):
        name, sep, value = part.strip().partition("=")
        if name:
            directives[name.strip().lower()] = value.strip().strip('"') if sep else None
    max_age = directives.get("max-age")
    return (
        max_age is not None
        and max_age.isdigit()
        and int(max_age) >= HSTS_MIN_MAX_AGE
        and "includesubdomains" in directives
        and directives["includesubdomains"] is None
    )


def security_header_problems(
    headers: Any, expect_hsts: bool, expect_hardening: bool = False
) -> list[str]:
    """Return the names of missing or wrong security headers (empty when all are right).

    ``expect_hsts`` requires one HSTS header with ``max-age`` of at least a year and
    ``includeSubDomains`` (#1013, see :func:`hsts_ok`).
    ``expect_hardening`` (F-12, #1013) also requires a ``Permissions-Policy`` and a
    ``Server`` header without a version number.
    """
    problems: list[str] = []
    if not headers.get("Content-Security-Policy"):
        problems.append("Content-Security-Policy")
    if (headers.get("X-Content-Type-Options") or "").lower() != "nosniff":
        problems.append("X-Content-Type-Options")
    if headers.get("Referrer-Policy") != REFERRER_POLICY:
        problems.append("Referrer-Policy")
    if expect_hsts and not hsts_ok(headers):
        problems.append("Strict-Transport-Security")
    if expect_hardening:
        if not headers.get("Permissions-Policy"):
            problems.append("Permissions-Policy")
        if SERVER_VERSION_RE.search(headers.get("Server") or ""):
            problems.append("Server (Version sichtbar)")
    return problems


def security_row(
    path: str, resp: Response, expect_hsts: bool, expect_hardening: bool = False
) -> Row:
    label = f"Security-Header {path}"
    if resp.status is None:
        return Row(label, FAIL, _describe(resp))
    problems = security_header_problems(resp.headers, expect_hsts, expect_hardening)
    if problems:
        return Row(label, FAIL, "fehlt oder falsch: " + ", ".join(problems))
    return Row(label, OK, "alle vorhanden")


def cache_row(resp: Response) -> Row:
    cache = resp.headers.get("Cache-Control") or ""
    ok = resp.status == 200 and "no-cache" in cache
    return Row(
        f"Cache {SERVICE_WORKER}",
        OK if ok else FAIL,
        f"Cache-Control: {cache or '(fehlt)'}",
    )


def broker_row(resp: Response) -> Row:
    """With the broker switched off, the route does not exist in prod: 404 is the only right answer."""
    return Row(
        f"Audit-Broker aus (POST {BROKER_PATH} = 404)",
        OK if resp.status == 404 else FAIL,
        _describe(resp),
    )


def version_row(expected: str, sources: Sequence[tuple[str, bytes]]) -> Row:
    """Search the quoted version literal in HTML, health body and same-origin JS bundles."""
    # Vite/rolldown inline the env value as a string literal; quotes depend on the bundler.
    needles = tuple(f"{q}{expected}{q}".encode() for q in ('"', "'", "`"))
    for label, body in sources:
        if any(needle in body for needle in needles):
            return Row(f"Version {expected}", OK, f"gefunden in {label}")
    return Row(
        f"Version {expected}",
        HINT,
        "nicht in HTML, Health oder JS-Bundle auffindbar; Version bitte manuell prüfen",
    )


def _asset_sources(base: str, page_url: str, html: bytes) -> list[tuple[str, bytes]]:
    """Fetch same-origin .js files referenced by the page (entry script and modulepreload chunks)."""
    origin = urllib.parse.urlsplit(base).netloc
    found: list[tuple[str, bytes]] = []
    seen: set[str] = set()
    for src in ASSET_RE.findall(html.decode("utf-8", errors="replace")):
        url = urllib.parse.urljoin(page_url, src)
        if (
            urllib.parse.urlsplit(url).netloc != origin
            or url in seen
            or len(seen) >= MAX_ASSETS
        ):
            continue
        seen.add(url)
        resp = fetch(url)
        if resp.status == 200:
            found.append((url, resp.body))
    return found


def run_checks(
    base: str,
    *,
    expect_hsts: bool = False,
    expect_hardening: bool = False,
    expect_no_broker: bool = False,
    expect_version: str | None = None,
) -> list[Row]:
    """Run all checks against ``base`` and return the rows in display order."""
    root = base.rstrip("/")
    rows = [health_row(fetch(root + HEALTH_PATH))]
    pages = {path: fetch(root + path) for path in PAGES}
    service_worker = fetch(root + SERVICE_WORKER)
    for path in PAGES:
        rows.append(status_row(f"Seite {path}", pages[path]))
    rows.append(status_row(f"Service Worker {SERVICE_WORKER}", service_worker))
    rows.append(cache_row(service_worker))
    for path in PAGES:
        rows.append(security_row(path, pages[path], expect_hsts, expect_hardening))
    rows.append(
        security_row(SERVICE_WORKER, service_worker, expect_hsts, expect_hardening)
    )
    if expect_no_broker:
        rows.append(broker_row(fetch(root + BROKER_PATH, method="POST")))
    if expect_version:
        home = pages["/"]
        sources: list[tuple[str, bytes]] = [
            (HEALTH_PATH, fetch(root + HEALTH_PATH).body),
            ("/", home.body),
        ]
        if home.status == 200:
            sources += _asset_sources(base, root + "/", home.body)
        rows.append(version_row(expect_version, sources))
    return rows


def render_table(rows: Sequence[Row]) -> str:
    width = max(len(row.check) for row in rows)
    lines = [f"{'Prüfung':<{width}}  {'Status':<8}  Detail"]
    lines += [f"{row.check:<{width}}  {row.status:<8}  {row.detail}" for row in rows]
    failed = sum(1 for row in rows if row.status == FAIL)
    lines.append("")
    lines.append(f"{len(rows)} Prüfungen, {failed} FEHLT")
    return "\n".join(lines)


def _base_url(value: str) -> str:
    parts = urllib.parse.urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise argparse.ArgumentTypeError("nur http:// oder https:// mit Host erlaubt")
    return value


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Smoke-Check einer Umgebung ohne Anmeldung (Health, Seiten, Header, Broker, Version).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=EPILOG,
    )
    parser.add_argument(
        "--base-url",
        required=True,
        type=_base_url,
        help="z. B. https://akt.example.com",
    )
    parser.add_argument(
        "--expect-hsts",
        action="store_true",
        help="HSTS mit includeSubDomains ist Pflicht (nur Prod: Caddy setzt HSTS, der Test-Proxy nicht)",
    )
    parser.add_argument(
        "--expect-hardening",
        action="store_true",
        help="Permissions-Policy ist Pflicht und Server ohne Version (nur Prod hinter Caddy, F-12)",
    )
    parser.add_argument(
        "--expect-no-audit-broker",
        action="store_true",
        help="POST /api/audit/token muss 404 liefern (nur Prod; auf Test antwortet der Broker mit 401)",
    )
    parser.add_argument(
        "--expect-version",
        metavar="V",
        help="Version suchen (z. B. 3.9.0); nur Hinweis, wenn nicht findbar",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    rows = run_checks(
        args.base_url,
        expect_hsts=args.expect_hsts,
        expect_hardening=args.expect_hardening,
        expect_no_broker=args.expect_no_audit_broker,
        expect_version=args.expect_version,
    )
    print(render_table(rows))
    return 1 if any(row.status == FAIL for row in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
