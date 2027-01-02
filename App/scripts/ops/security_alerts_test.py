#!/usr/bin/env python3
"""Tests for security_alerts.py: the real script against made-up day files, a stub for docker and a local
HTTP server as ntfy. The limits here are test values.

    python3 -m unittest App/scripts/ops/security_alerts_test.py
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name("security_alerts.py")
UNITS = SCRIPT.parent.parent / "systemd"
ADDRESS = "ab" * 32


class Ntfy(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        self.server.requests.append((self.headers["Title"], self.headers["Priority"], body))
        if self.server.status == 0:
            self.wfile.write(b"no http\r\n\r\n")  # http.client.BadStatusLine
            return
        self.send_response(self.server.status)
        if self.server.status in (301, 302, 303, 307, 308):
            self.send_header("Location", "/elsewhere")
        self.end_headers()

    def do_GET(self):  # a followed redirect would arrive here and succeed
        self.server.requests.append(("followed", "", self.path))
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_args):
        pass


class SecurityAlertsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.events, self.state, binaries = root / "events", root / "state", root / "bin"
        for directory in (self.events, self.state, binaries):
            directory.mkdir()
        docker = binaries / "docker"
        docker.write_text('#!/bin/sh\necho "${STUB_STATE:-running}"\n')
        docker.chmod(0o755)
        self.server = HTTPServer(("127.0.0.1", 0), Ntfy)
        self.server.requests, self.server.status = [], 200
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.env = {
            "PATH": f"{binaries}:{os.environ['PATH']}",
            "NTFY_URL": f"http://127.0.0.1:{self.server.server_port}/topic",
            "SECURITY_EVENTS_DIR": str(self.events),
            "STATE_DIRECTORY": str(self.state),
            "SECURITY_ALERT_R1": "4/10",
            "SECURITY_ALERT_R2": "6/10",
            "SECURITY_ALERT_R5": "2/10",
            "SECURITY_ALERT_RETRY_SECONDS": "0",
        }
        self.now = time.time()

    def write(self, event, age=60.0, count=1, end="\n", **fields):
        at = datetime.fromtimestamp(self.now - age, timezone.utc)
        line = json.dumps({"event": event, "timestamp": at.strftime("%Y-%m-%dT%H:%M:%S.123Z"), "environment": "production", **fields})
        with (self.events / f"security-{at:%Y-%m-%d}.jsonl").open("a") as file:
            file.write((line + end) * count)

    def run_script(self, expected=0, **env):
        """Run once; return the messages this run sent as (priority, text)."""
        self.server.requests.clear()
        self.result = subprocess.run([sys.executable, str(SCRIPT)], env={**self.env, **env}, capture_output=True, text=True, check=False)
        self.assertEqual(self.result.returncode, expected, self.result.stderr)
        return [(priority, text) for _title, priority, text in self.server.requests]

    def pass_an_hour(self):
        file = self.state / "state.json"
        state = json.loads(file.read_text())
        for rule in state["rules"].values():
            rule["sent"] -= 3600
        file.write_text(json.dumps(state))

    def test_first_run_does_not_report_old_events(self):
        self.write("jwt.refresh_reuse", count=3)
        self.assertEqual(self.run_script(), [])
        self.assertEqual(self.run_script(), [])

    def test_first_run_needs_readable_events(self):
        self.run_script(expected=1, SECURITY_EVENTS_DIR=str(self.events / "missing"))
        self.assertFalse((self.state / "state.json").exists())

    def test_rules_where_every_event_counts(self):
        self.run_script()
        self.write("jwt.refresh_reuse")
        self.write("audit.admin_privileged_action", count=2)
        self.write("audit.reauth_rate_limited")
        self.write("audit.access_denied")
        self.write("audit.broker_lockout")
        self.write("config.trusted_proxies_unset")
        self.write("config.trusted_proxies_unset", environment="testing")
        self.write("jwt.refresh_race")
        self.write("demo.start")
        self.assertEqual(
            self.run_script(),
            [
                ("high", "R3 Reused refresh tokens: 1"),
                ("low", "R4 Privileged admin actions: 2"),
                ("high", "R5 Failed password confirmations of an admin: 1"),
                ("default", "R6 Refused audit access: 2"),
                ("high", "R7 Trusted proxies not set: 1"),
            ],
        )

    def test_limit_per_address(self):
        self.run_script()
        self.write("auth.login_failed", count=3, client_ip_hmac=ADDRESS, org_slug="a")
        self.write("auth.login_failed", count=2, client_ip_hmac="cd" * 32, org_slug="b")
        self.assertEqual(self.run_script(), [])
        # The fourth one in a later run: the earlier ones are remembered.
        self.write("auth.login_failed", client_ip_hmac=ADDRESS, org_slug="c")
        self.assertEqual(self.run_script(), [("default", "R1 Failed logins from one address: 4")])

    def test_events_after_the_limit_keep_counting(self):
        self.run_script()
        self.write("auth.login_failed", count=5, client_ip_hmac=ADDRESS, org_slug="a")
        self.assertEqual(self.run_script(), [("default", "R1 Failed logins from one address: 5")])
        for age in (50, 40):  # one by one, each below the limit alone
            self.write("auth.login_failed", age=age, client_ip_hmac=ADDRESS, org_slug="b")
            self.assertEqual(self.run_script(), [])
        self.pass_an_hour()
        self.write("auth.login_failed", age=30, client_ip_hmac=ADDRESS, org_slug="c")
        self.assertEqual(self.run_script(), [("default", "R1 Failed logins from one address: 3")])

    def test_state_stays_small_in_a_flood(self):
        self.run_script()
        self.write("auth.login_failed", count=5000, client_ip_hmac=ADDRESS)
        self.assertEqual(self.run_script()[0], ("default", "R1 Failed logins from one address: 5000"))
        self.assertLess((self.state / "state.json").stat().st_size, 5000)

    def test_customer_logins_and_claims_have_their_own_rule(self):
        self.run_script()
        self.write("auth.login_failed", client_ip_hmac=ADDRESS, count=3)
        self.write("customer_auth.login_failed", client_ip_hmac=ADDRESS, count=3)
        self.assertEqual(self.run_script(), [])
        self.write("customer_claim.failed", client_ip_hmac=ADDRESS)
        self.assertEqual(self.run_script(), [("default", "R1-customer Failed customer logins and claims from one address: 4")])

    def test_a_full_log_file_is_reported(self):
        self.run_script()
        self.write("audit.log_file_full")
        self.assertEqual(self.run_script(), [("high", "Log-full Log file full, events may be missing: 1")])

    def test_limit_needs_the_events_within_the_window(self):
        self.run_script()
        for age in (900, 890, 880, 60):
            self.write("auth.login_failed", age=age, client_ip_hmac=ADDRESS)
        self.assertEqual(self.run_script(), [])

    def test_late_lines_are_judged_by_the_time_of_the_event(self):
        self.run_script()
        self.write("auth.login_failed", age=6 * 3600, count=4, client_ip_hmac=ADDRESS)
        self.assertEqual(self.run_script(), [("default", "R1 Failed logins from one address: 4")])

    def test_events_around_midnight_are_in_two_files(self):
        self.run_script()
        for day, second in (("2027-01-01", "23:59:58"), ("2027-01-02", "00:00:03")):
            line = json.dumps({"event": "auth.login_failed", "timestamp": f"{day}T{second}Z", "client_ip_hmac": ADDRESS})
            (self.events / f"security-{day}.jsonl").write_text((line + "\n") * 2)
        self.assertEqual(self.run_script(), [("default", "R1 Failed logins from one address: 4")])

    def test_limit_per_organization(self):
        self.run_script()
        for number in range(6):
            self.write("auth.login_failed", client_ip_hmac=f"{number:064x}", org_slug="verein")
        self.assertEqual(self.run_script(), [("high", "R2 Failed logins in one organization: 6")])

    def test_events_without_an_address_are_not_one_address(self):
        self.run_script()
        for number in range(5):
            self.write("auth.login_failed", org_slug=f"o{number}")
        self.assertEqual(self.run_script(), [])

    def test_limit_per_admin(self):
        self.run_script()
        self.write("audit.admin_reauth_failed", actor_id=1)
        self.write("audit.admin_reauth_failed", actor_id=2)
        self.assertEqual(self.run_script(), [])
        self.write("audit.admin_reauth_failed", actor_id=2)
        self.assertEqual(self.run_script(), [("high", "R5 Failed password confirmations of an admin: 2")])

    def test_one_message_per_hour_and_none_is_lost(self):
        self.run_script()
        self.write("jwt.refresh_reuse")
        self.assertEqual(len(self.run_script()), 1)
        self.write("jwt.refresh_reuse", count=2)
        self.assertEqual(self.run_script(), [])
        self.write("audit.access_denied")  # other rules are not held back
        self.assertEqual(self.run_script(), [("default", "R6 Refused audit access: 1")])
        self.pass_an_hour()
        self.assertEqual(self.run_script(), [("high", "R3 Reused refresh tokens: 2")])
        self.pass_an_hour()
        self.assertEqual(self.run_script(), [])

    def test_undelivered_message_is_sent_by_the_next_run(self):
        self.run_script()
        self.write("jwt.refresh_reuse")
        for self.server.status in (500, 301, 302, 303, 307, 308, 304, 0):
            with self.subTest(status=self.server.status):
                self.assertEqual(len(self.run_script(expected=1)), 1)
                self.assertIn("R3 could not be sent", self.result.stderr)
                self.assertNotIn("/topic", self.result.stdout + self.result.stderr)
        self.server.status = 200
        self.write("jwt.refresh_reuse")
        self.assertEqual(self.run_script(), [("high", "R3 Reused refresh tokens: 2")])

    def test_unusable_urls_are_never_printed(self):
        self.run_script()
        self.write("jwt.refresh_reuse")
        for url in ("secret-topic", "http://127.0.0.1:port/secret-topic", "http://127.0.0.1:1/secret topic", "http://127.0.0.1:1/secret-topic"):
            self.run_script(expected=1, NTFY_URL=url)
            self.assertNotIn("secret", self.result.stdout + self.result.stderr)
            self.assertNotIn("Traceback", self.result.stderr)

    def test_state_is_saved_after_each_delivery(self):
        """If the run is killed at the second message, the next one repeats only that."""
        self.run_script()
        self.write("jwt.refresh_reuse")
        self.write("audit.admin_privileged_action")
        answer, hang = Ntfy.do_POST, threading.Event()

        def hang_at_r4(handler):
            if self.server.requests:
                hang.wait(20)
                return
            answer(handler)

        Ntfy.do_POST = hang_at_r4
        try:
            self.server.requests.clear()
            with self.assertRaises(subprocess.TimeoutExpired):
                subprocess.run([sys.executable, str(SCRIPT)], env=self.env, capture_output=True, timeout=3, check=False)
        finally:
            hang.set()
            Ntfy.do_POST = answer
        self.assertEqual(self.run_script(), [("low", "R4 Privileged admin actions: 1")])

    def test_unfinished_line_waits_for_the_next_run(self):
        self.run_script()
        self.write("jwt.refresh_reuse", end="")
        self.assertEqual(self.run_script(), [])
        with next(self.events.iterdir()).open("a") as file:
            file.write("\n")
        self.assertEqual(self.run_script(), [("high", "R3 Reused refresh tokens: 1")])

    def test_problems_with_the_source_are_reported_once_per_hour(self):
        warning = [("high", "Source Security events not readable or collector stopped: 1")]
        self.run_script()
        self.assertEqual(self.run_script(STUB_STATE="restarting"), warning)
        self.assertEqual(self.run_script(STUB_STATE="restarting"), [])
        self.pass_an_hour()
        self.assertEqual(self.run_script(SECURITY_EVENTS_DIR=str(self.events / "missing"))[0][0], "high")
        self.pass_an_hour()
        (self.events / "security-2027-01-01.jsonl").write_text("broken\n[]\n")
        self.assertEqual(self.run_script(), warning)
        self.assertIn("invalid line in security-2027-01-01.jsonl", self.result.stderr)

    def test_deleted_files_are_forgotten(self):
        self.write("jwt.refresh_reuse")
        self.run_script()
        for path in self.events.iterdir():
            path.unlink()
        self.assertEqual(self.run_script(), [])
        self.assertEqual(json.loads((self.state / "state.json").read_text())["offsets"], {})

    def test_messages_hold_no_details(self):
        self.run_script()
        self.write("auth.login_failed", count=8, client_ip_hmac=ADDRESS, org_slug="verein", user_id="u-123")
        self.run_script()
        self.assertEqual({title for title, _, _ in self.server.requests}, {"tombola security"})
        sent = str(self.server.requests) + self.result.stdout + self.result.stderr
        for detail in (ADDRESS, "verein", "u-123", os.uname().nodename):
            self.assertNotIn(detail, sent)

    def test_without_topic_the_journal_has_the_message(self):
        self.run_script()
        self.write("jwt.refresh_reuse")
        self.assertEqual(self.run_script(NTFY_URL=""), [])
        self.assertIn("R3 Reused refresh tokens: 1", self.result.stdout)

    def test_limits_are_required(self):
        for value in ("", "0/10", "4", "4/x"):
            self.run_script(expected=1, SECURITY_ALERT_R2=value)
            self.assertIn("SECURITY_ALERT_R2", self.result.stderr)

    def test_alert_hook_accepts_only_2xx(self):
        unit = (UNITS / "tombola-security-alerts-alert@.service").read_text()
        command = next(line for line in unit.splitlines() if line.startswith("ExecStart=/bin/sh -c '"))[len("ExecStart=/bin/sh -c '") : -1]
        command = command.replace("%%", "%").replace("%i", "unit")
        for status, sent in ((200, True), (302, False), (500, False)):
            self.server.status = status
            self.server.requests.clear()
            result = subprocess.run(["/bin/sh", "-c", command], env=self.env, capture_output=True, text=True, check=False)
            self.assertEqual((result.returncode == 0, len(self.server.requests)), (sent, 1))
            self.assertNotIn("/topic", result.stdout + result.stderr)

    def test_units(self):
        service = (UNITS / "tombola-security-alerts.service").read_text()
        self.assertIn("OnFailure=tombola-security-alerts-alert@%n.service\n", service)
        self.assertRegex(service, r"(?m)^ExecStart=.*/App/scripts/ops/security_alerts\.py$")
        self.assertIn("StateDirectory=tombola-security-alerts\n", service)
        self.assertTrue(os.access(SCRIPT, os.X_OK))


if __name__ == "__main__":
    unittest.main()
