"""Tests for scripts/release/smoke_check.py against a local http.server stub (no internet).

Run: python3 -m unittest scripts/release/smoke_check_test.py
"""

from __future__ import annotations

import contextlib
import io
import socket
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke_check as sc

VERSION = "3.9.0"
CSP = "default-src 'self'; frame-ancestors 'none'"


PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=()"


def security(hsts: bool = False, hardened: bool = False) -> dict[str, str]:
    headers = {
        "Content-Security-Policy": CSP,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    if hsts:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if hardened:
        headers["Permissions-Policy"] = PERMISSIONS_POLICY
    return headers


def green_routes(hsts: bool = False, hardened: bool = False) -> dict:
    """Routes of a healthy environment: (method, path) -> (status, headers, body)."""
    return {
        ("GET", "/api/health"): (200, {}, b'{"status": "healthy"}'),
        ("GET", "/"): (
            200,
            security(hsts, hardened),
            b'<html><script type="module" src="/assets/index.js"></script></html>',
        ),
        ("GET", "/kunde/"): (200, security(hsts, hardened), b"<html></html>"),
        ("GET", "/sw.js"): (
            200,
            {**security(hsts, hardened), "Cache-Control": "no-cache"},
            b"self.skipWaiting();",
        ),
        ("GET", "/assets/index.js"): (
            200,
            {},
            f"const appVersion = `{VERSION}`;".encode(),
        ),
        ("POST", "/api/audit/token"): (404, {}, b'{"error_code": "not_found"}'),
    }


class _Stub(BaseHTTPRequestHandler):
    routes: ClassVar[dict] = {}

    def _serve(self, method: str) -> None:
        status, headers, body = self.routes.get(
            (method, self.path.split("?")[0]), (404, {}, b"")
        )
        self.send_response(status)
        for name, value in headers.items():
            for item in value if isinstance(value, list) else [value]:
                self.send_header(name, item)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self._serve("GET")

    def do_POST(self) -> None:
        self._serve("POST")

    def log_message(self, *args) -> None:  # silence the default stderr log
        return


class StubCase(unittest.TestCase):
    # BaseHTTPRequestHandler's default `Server: BaseHTTP/0.6 Python/3.x` carries a version.
    server_header = "BaseHTTP/0.6"

    def setUp(self) -> None:
        self.routes = green_routes()
        handler = type(
            "StubHandler",
            (_Stub,),
            {
                "routes": self.routes,
                "server_version": self.server_header,
                "sys_version": "",
            },
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        )
        self.thread.start()
        self.addCleanup(self._stop)

    def _stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def run_check(self, *flags: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sc.main(["--base-url", self.base_url, *flags])
        return code, out.getvalue()

    @staticmethod
    def row(output: str, prefix: str) -> str:
        return next(line for line in output.splitlines() if line.startswith(prefix))


class SmokeCheckTest(StubCase):
    def test_green_environment_exits_zero(self):
        code, out = self.run_check(
            "--expect-no-audit-broker", "--expect-version", VERSION
        )
        self.assertEqual(code, 0, out)
        self.assertIn("OK", self.row(out, "Version 3.9.0"))
        self.assertIn("10 Prüfungen, 0 FEHLT", out)

    def test_missing_header_fails_and_names_it(self):
        self.routes[("GET", "/")] = (
            200,
            {k: v for k, v in security().items() if k != "X-Content-Type-Options"},
            b"<html></html>",
        )
        code, out = self.run_check()
        self.assertEqual(code, 1)
        line = self.row(out, "Security-Header /")
        self.assertIn("FEHLT", line)
        self.assertIn("X-Content-Type-Options", line)

    def test_broker_404_is_the_expected_answer(self):
        code, out = self.run_check("--expect-no-audit-broker")
        self.assertEqual(code, 0, out)
        self.assertIn("OK", self.row(out, "Audit-Broker aus"))

    def test_broker_answering_on_prod_fails(self):
        self.routes[("POST", "/api/audit/token")] = (
            401,
            {},
            b'{"error_code": "audit.broker_key_invalid"}',
        )
        code, out = self.run_check("--expect-no-audit-broker")
        self.assertEqual(code, 1)
        self.assertIn("FEHLT", self.row(out, "Audit-Broker aus"))

    def test_hsts_only_required_with_flag(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        code, out = self.run_check("--expect-hsts")
        self.assertEqual(code, 1)
        self.assertIn(
            "Strict-Transport-Security", self.row(out, "Security-Header /kunde/")
        )

    def test_hsts_present_passes_with_flag(self):
        self.routes.update(green_routes(hsts=True))
        code, out = self.run_check("--expect-hsts")
        self.assertEqual(code, 0, out)

    def _with_hsts(self, value) -> None:
        """Serve every route that carries HSTS with ``value`` instead (a list sends duplicates)."""
        self.routes.update(green_routes(hsts=True))
        for key, (status, headers, body) in list(self.routes.items()):
            if "Strict-Transport-Security" in headers:
                self.routes[key] = (status, {**headers, "Strict-Transport-Security": value}, body)

    def assert_hsts_rejected(self, value) -> None:
        self._with_hsts(value)
        code, out = self.run_check("--expect-hsts")
        self.assertEqual(code, 1, out)
        self.assertIn(
            "Strict-Transport-Security", self.row(out, "Security-Header /kunde/")
        )

    def test_hsts_without_include_subdomains_fails_with_flag(self):
        """#1013: the maintainer decided on includeSubDomains, so max-age alone is not enough."""
        self.assert_hsts_rejected("max-age=31536000")

    def test_hsts_max_age_zero_fails_with_flag(self):
        """max-age=0 tells the browser to drop HSTS, even with includeSubDomains."""
        self.assert_hsts_rejected("max-age=0; includeSubDomains")

    def test_hsts_short_max_age_fails_with_flag(self):
        self.assert_hsts_rejected("max-age=86400; includeSubDomains")

    def test_hsts_include_subdomains_with_value_fails_with_flag(self):
        """includeSubDomains must be its own valueless directive, not a substring."""
        self.assert_hsts_rejected("max-age=31536000; includeSubDomains=false")

    def test_hsts_duplicate_header_fails_with_flag(self):
        """Browsers honour only the first HSTS header (RFC 6797 8.1), so duplicates are an error."""
        self.assert_hsts_rejected(
            ["max-age=31536000; includeSubDomains", "max-age=31536000; includeSubDomains"]
        )

    def test_hsts_directives_parse_case_and_space_insensitively(self):
        self._with_hsts("MAX-AGE=63072000 ;  includesubdomains")
        code, out = self.run_check("--expect-hsts")
        self.assertEqual(code, 0, out)

    def test_hardening_only_required_with_flag(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        code, out = self.run_check("--expect-hardening")
        self.assertEqual(code, 1)
        line = self.row(out, "Security-Header /")
        self.assertIn("Permissions-Policy", line)
        self.assertIn("Server", line)

    def test_unhealthy_is_not_healthy_despite_substring(self):
        self.routes[("GET", "/api/health")] = (503, {}, b'{"status": "unhealthy"}')
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("FEHLT", self.row(out, "API-Health"))

    def test_service_worker_must_not_be_cached(self):
        self.routes[("GET", "/sw.js")] = (200, security(), b"self.skipWaiting();")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("FEHLT", self.row(out, "Cache /sw.js"))

    def test_version_not_found_is_only_a_hint(self):
        code, out = self.run_check("--expect-version", "9.9.9")
        self.assertEqual(code, 0, out)
        self.assertIn("HINWEIS", self.row(out, "Version 9.9.9"))

    def test_unreachable_environment_fails_without_traceback(self):
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sc.main(["--base-url", f"http://127.0.0.1:{port}"])
        self.assertEqual(code, 1)
        self.assertIn("nicht erreichbar", out.getvalue())

    def test_only_http_and_https_are_accepted(self):
        with (
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as caught,
        ):
            sc.main(["--base-url", "file:///etc/passwd"])
        self.assertEqual(caught.exception.code, 2)


class HardenedSmokeCheckTest(StubCase):
    """F-12 (#1013): a hardened edge sends Permissions-Policy and no version in `Server`."""

    server_header = "nginx"

    def test_hardened_environment_passes_with_flag(self):
        self.routes.update(green_routes(hardened=True))
        code, out = self.run_check("--expect-hardening")
        self.assertEqual(code, 0, out)

    def test_missing_permissions_policy_fails_with_flag(self):
        self.routes.update(green_routes(hardened=True))
        self.routes[("GET", "/kunde/")] = (200, security(), b"<html></html>")
        code, out = self.run_check("--expect-hardening")
        self.assertEqual(code, 1)
        line = self.row(out, "Security-Header /kunde/")
        self.assertIn("Permissions-Policy", line)
        self.assertNotIn("Server", line)


if __name__ == "__main__":
    unittest.main()
