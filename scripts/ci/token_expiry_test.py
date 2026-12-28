"""Tests for scripts/ci/token_expiry.py (AT-272, #911). Run: python3 -m unittest scripts/ci/token_expiry_test.py

No network: the opener is a fake, registers are temporary files, and the repo register is only
read. The YAML cross-check runs only where PyYAML is installed.
"""

import datetime as dt
import io
import json
import re
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import token_expiry as te  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTER = REPO_ROOT / ".github" / "token-register.yml"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "token-expiry.yml"
DOC = "Docs/documentation/ops/release/release-playbook.md"
TODAY = dt.date(2027, 1, 10)
THRESHOLD = 14
HEADER = te.HEADER
FAKE_SECRET = "ghp_" + "F" * 20  # not a real token; only checks that the value never reaches output


class FakeResponse:
    def __init__(self, headers: dict[str, str]):
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def opener_with(headers: dict[str, str]):
    return lambda request, timeout=30: FakeResponse(headers)


def opener_raising(code: int):
    def opener(request, timeout=30):
        raise urllib.error.HTTPError(request.full_url, code, "err", {}, None)

    return opener


def no_network(*args, **kwargs):
    raise AssertionError("kein Netzwerkzugriff erwartet")


def token(expiry: str = "auto", name: str = "PROJECT_TOKEN") -> te.Token:
    return te.Token(name, "Testzweck", "Repo-Secret", expiry, DOC, "MaxNize")


def entry(name: str = "PROJECT_TOKEN", expiry: str = "auto", **overrides: str) -> str:
    fields = {"purpose": "Testzweck", "location": "Repo-Secret", "expiry": expiry, "renewal_doc": DOC, "owner": "MaxNize"}
    fields.update(overrides)
    return "\n".join([f"  - name: {name}", *(f"    {key}: {value}" for key, value in fields.items())])


def register(*entries: str) -> str:
    return "# Kommentar\n\ntokens:\n" + "\n".join(entries) + "\n"


def entry_dict(**overrides: str) -> dict[str, str]:
    fields = {"name": "PROJECT_TOKEN", "purpose": "Testzweck", "location": "Repo-Secret", "expiry": "auto",
              "renewal_doc": DOC, "owner": "MaxNize"}
    fields.update(overrides)
    return fields


class ParseRegisterTests(unittest.TestCase):
    def test_parses_entries_and_skips_comments(self):
        entries = te.parse_register(register(entry(), entry("CODECOV_TOKEN", "unset")))
        self.assertEqual([e["name"] for e in entries], ["PROJECT_TOKEN", "CODECOV_TOKEN"])
        self.assertEqual(entries[1]["expiry"], "unset")

    def test_hash_inside_value_is_kept(self):
        entries = te.parse_register(register(entry(renewal_doc=f"{DOC}#anker")))
        self.assertEqual(entries[0]["renewal_doc"], f"{DOC}#anker")

    def test_comment_after_space_is_removed(self):
        entries = te.parse_register(register(entry(expiry="auto   # Kommentar")))
        self.assertEqual(entries[0]["expiry"], "auto")

    def test_quotes_are_removed(self):
        entries = te.parse_register(register(entry(expiry='"2027-02-01"')))
        self.assertEqual(entries[0]["expiry"], "2027-02-01")

    def test_unclosed_quote_rejected(self):
        with self.assertRaises(te.RegisterError):
            te.parse_register(register(entry(expiry='"2027-02-01')))

    def test_file_must_start_with_tokens_list(self):
        with self.assertRaises(te.RegisterError):
            te.parse_register("name: X\n")
        with self.assertRaises(te.RegisterError):
            te.parse_register("# nur Kommentar\n")

    def test_unsupported_line_error_does_not_echo_content(self):
        with self.assertRaises(te.RegisterError) as ctx:
            te.parse_register(register(entry()) + "geheimer Inhalt ohne Format\n")
        self.assertNotIn("geheimer Inhalt", str(ctx.exception))

    def test_duplicate_field_rejected(self):
        with self.assertRaises(te.RegisterError):
            te.parse_register(register(entry() + "\n    owner: Jemand"))

    def test_field_before_item_rejected(self):
        with self.assertRaises(te.RegisterError):
            te.parse_register("tokens:\n    owner: MaxNize\n")


class ValidateTests(unittest.TestCase):
    def test_valid_entry_has_no_problems(self):
        self.assertEqual(te.validate_entries([entry_dict()], REPO_ROOT), [])

    def test_missing_field_reported(self):
        fields = entry_dict()
        del fields["owner"]
        self.assertTrue(any("'owner' fehlt" in p for p in te.validate_entries([fields], REPO_ROOT)))

    def test_empty_field_reported(self):
        problems = te.validate_entries([entry_dict(purpose="")], REPO_ROOT)
        self.assertTrue(any("'purpose' ist leer" in p for p in problems))

    def test_unknown_field_rejected(self):
        problems = te.validate_entries([entry_dict(value="x")], REPO_ROOT)
        self.assertTrue(any("unbekanntes Feld 'value'" in p for p in problems))

    def test_secret_like_value_rejected_without_echo(self):
        problems = te.validate_entries([entry_dict(purpose=FAKE_SECRET)], REPO_ROOT)
        self.assertTrue(any("sieht nach einem Token aus" in p for p in problems))
        self.assertFalse(any(FAKE_SECRET in p for p in problems))

    def test_name_must_be_upper_snake(self):
        problems = te.validate_entries([entry_dict(name="project_token")], REPO_ROOT)
        self.assertTrue(any("GROSS_GESCHRIEBEN" in p for p in problems))

    def test_duplicate_name_rejected(self):
        problems = te.validate_entries([entry_dict(), entry_dict()], REPO_ROOT)
        self.assertTrue(any("doppelt" in p for p in problems))

    def test_invalid_dates_rejected(self):
        for value in ("2027-13-01", "27-01-01", "20270101"):
            with self.subTest(value=value):
                problems = te.validate_entries([entry_dict(name="CODECOV_TOKEN", expiry=value)], REPO_ROOT)
                self.assertTrue(any("expiry muss" in p for p in problems))

    def test_auto_only_for_project_token(self):
        problems = te.validate_entries([entry_dict(name="CODECOV_TOKEN", expiry="auto")], REPO_ROOT)
        self.assertTrue(any("'auto' ist nur für PROJECT_TOKEN" in p for p in problems))

    def test_renewal_doc_must_exist_under_docs(self):
        missing = te.validate_entries([entry_dict(renewal_doc="Docs/gibt/es/nicht.md")], REPO_ROOT)
        self.assertTrue(any("existiert nicht" in p for p in missing))
        outside = te.validate_entries([entry_dict(renewal_doc="README.md")], REPO_ROOT)
        self.assertTrue(any("unter Docs/" in p for p in outside))

    def test_empty_register_rejected(self):
        self.assertTrue(te.validate_entries([], REPO_ROOT))

    def test_repo_register_is_valid(self):
        tokens = te.load_register(REGISTER, REPO_ROOT)
        self.assertEqual({t.name for t in tokens}, {"PROJECT_TOKEN", "GHCR_PULL_TOKEN", "CODECOV_TOKEN"})
        self.assertEqual({t.expiry for t in tokens}, {"auto", "unset"})


class YamlCompatTests(unittest.TestCase):
    def setUp(self):
        try:
            import yaml  # noqa: PLC0415
        except ImportError:
            self.skipTest("PyYAML nicht installiert")
        self.yaml = yaml

    def test_repo_register_matches_real_yaml(self):
        text = REGISTER.read_text(encoding="utf-8")
        self.assertEqual(te.parse_register(text), self.yaml.safe_load(text)["tokens"])

    def test_hash_and_quotes_match_real_yaml(self):
        text = register(entry(renewal_doc=f"{DOC}#anker", expiry='"2027-02-01"'))
        self.assertEqual(te.parse_register(text), self.yaml.safe_load(text)["tokens"])


class EvaluateTests(unittest.TestCase):
    def test_near_expiry_dates(self):
        cases = {-1: "expired", 0: "due", 13: "due", 14: "due", 15: "ok"}
        for days, state in cases.items():
            with self.subTest(days=days):
                verdict = te.evaluate_date(token("2027-01-01"), TODAY + dt.timedelta(days=days), TODAY, THRESHOLD)
                self.assertEqual(verdict.state, state)

    def test_threshold_is_a_parameter(self):
        verdict = te.evaluate_date(token(), TODAY + dt.timedelta(days=20), TODAY, 30)
        self.assertEqual(verdict.state, "due")

    def test_unset_and_none_states(self):
        self.assertEqual(te.check_token(token("unset", "CODECOV_TOKEN"), "", TODAY, THRESHOLD, no_network).state, "unset")
        none_verdict = te.check_token(token("none", "CODECOV_TOKEN"), "", TODAY, THRESHOLD, no_network)
        self.assertEqual(none_verdict.state, "ok")

    def test_manual_date_uses_threshold(self):
        due = te.check_token(token("2027-01-20", "GHCR_PULL_TOKEN"), "", TODAY, THRESHOLD, no_network)
        self.assertEqual(due.state, "due")
        self.assertEqual(due.expiry, dt.date(2027, 1, 20))


class GithubHeaderTests(unittest.TestCase):
    def check(self, opener, secret=FAKE_SECRET):
        return te.check_token(token(), secret, TODAY, THRESHOLD, opener)

    def test_header_inside_threshold_is_due(self):
        verdict = self.check(opener_with({HEADER: "2027-01-20 00:00:00 UTC"}))
        self.assertEqual(verdict.state, "due")
        self.assertIn("in 10 Tagen", verdict.message)

    def test_header_far_away_is_ok(self):
        self.assertEqual(self.check(opener_with({HEADER: "2027-02-01 00:00:00 UTC"})).state, "ok")

    def test_header_missing_is_reported(self):
        self.assertEqual(self.check(opener_with({})).state, "no_expiry_header")

    def test_rejected_token(self):
        verdict = self.check(opener_raising(401))
        self.assertEqual(verdict.state, "rejected")
        self.assertIn("HTTP 401", verdict.message)

    def test_server_error_is_not_a_token_problem(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.check(opener_raising(500))

    def test_missing_secret_makes_no_request(self):
        verdict = te.check_token(token(), "", TODAY, THRESHOLD, no_network)
        self.assertEqual(verdict.state, "missing_secret")

    def test_secret_value_never_in_messages(self):
        for opener in (opener_with({HEADER: "2027-01-20 00:00:00 UTC"}), opener_raising(401), opener_with({})):
            self.assertNotIn(FAKE_SECRET, self.check(opener).message)


class PlanTests(unittest.TestCase):
    def run_plan(self, text, open_titles=(), env=None, opener=no_network, doc_base_url=""):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "register.yml").write_text(text, encoding="utf-8")
            (root / "open.json").write_text(json.dumps([{"title": t} for t in open_titles]), encoding="utf-8")
            argv = [
                "plan", "--register", str(root / "register.yml"), "--repo-root", str(REPO_ROOT),
                "--open-issues", str(root / "open.json"), "--reminders-dir", str(root / "out"),
                "--today", TODAY.isoformat(), "--doc-base-url", doc_base_url,
            ]
            out = io.StringIO()
            with redirect_stdout(out):
                code = te.main(argv, opener=opener, env=env or {})
            plan_file = root / "out" / "plan.json"
            if not plan_file.exists():
                return code, out.getvalue(), [], {}
            items = json.loads(plan_file.read_text(encoding="utf-8"))
            bodies = {item["token"]: Path(item["body_file"]).read_text(encoding="utf-8") for item in items}
            return code, out.getvalue(), items, bodies

    def test_due_auto_and_unset_get_one_reminder_each(self):
        text = register(entry("PROJECT_TOKEN", "auto"), entry("GHCR_PULL_TOKEN", "unset"), entry("CODECOV_TOKEN", "none"))
        code, _, items, _ = self.run_plan(text, env={"PROJECT_TOKEN": FAKE_SECRET},
                                          opener=opener_with({HEADER: "2027-01-20 00:00:00 UTC"}))
        self.assertEqual(code, te.EXIT_OK)
        self.assertEqual([item["token"] for item in items], ["PROJECT_TOKEN", "GHCR_PULL_TOKEN"])
        self.assertEqual(items[0]["title"], "Token-Erinnerung: PROJECT_TOKEN erneuern (Ablauf 2027-01-20)")
        self.assertEqual(items[1]["title"], "Token-Erinnerung: GHCR_PULL_TOKEN Ablaufdatum eintragen")

    def test_open_reminder_prevents_duplicate(self):
        text = register(entry("PROJECT_TOKEN", "auto"))
        _, out, items, _ = self.run_plan(
            text,
            open_titles=["Token-Erinnerung: PROJECT_TOKEN erneuern (Ablauf 2027-01-20)"],
            env={"PROJECT_TOKEN": FAKE_SECRET},
            opener=opener_with({HEADER: "2027-01-20 00:00:00 UTC"}),
        )
        self.assertEqual(items, [])
        self.assertIn("kein neues", out)

    def test_other_titles_do_not_block(self):
        text = register(entry("PROJECT_TOKEN", "auto"))
        _, _, items, _ = self.run_plan(
            text,
            open_titles=["Token-Erinnerung: PROJECT_TOKEN_ALT prüfen", "Einkauf für den Adventskalender"],
            env={"PROJECT_TOKEN": FAKE_SECRET},
            opener=opener_with({HEADER: "2027-01-20 00:00:00 UTC"}),
        )
        self.assertEqual(len(items), 1)

    def test_body_has_priority_steps_link_and_no_secret(self):
        text = register(entry("PROJECT_TOKEN", "auto"))
        _, _, _, bodies = self.run_plan(
            text,
            env={"PROJECT_TOKEN": FAKE_SECRET},
            opener=opener_with({HEADER: "2027-01-20 00:00:00 UTC"}),
            doc_base_url="https://github.com/example/repo/blob/main/",
        )
        body = bodies["PROJECT_TOKEN"]
        self.assertIn("**Priorität: P1**", body)
        self.assertIn(f"https://github.com/example/repo/blob/main/{DOC}", body)
        self.assertIn("Nie in Chat, Issue, Commit oder Log", body)
        self.assertNotIn(FAKE_SECRET, body)

    def test_unset_body_offers_none(self):
        _, _, _, bodies = self.run_plan(register(entry("CODECOV_TOKEN", "unset")))
        self.assertIn("'none'", bodies["CODECOV_TOKEN"])

    def test_missing_secret_gets_reminder(self):
        _, _, items, _ = self.run_plan(register(entry("PROJECT_TOKEN", "auto")))
        self.assertEqual(items[0]["title"], "Token-Erinnerung: PROJECT_TOKEN prüfen")

    def test_nothing_to_remind_makes_no_request(self):
        _, _, items, _ = self.run_plan(register(entry("CODECOV_TOKEN", "none"), entry("GHCR_PULL_TOKEN", "2027-06-01")))
        self.assertEqual(items, [])

    def test_invalid_register_fails_without_plan(self):
        code, out, items, _ = self.run_plan(register(entry("PROJECT_TOKEN", "auto", value="x")))
        self.assertEqual(code, te.EXIT_INVALID)
        self.assertEqual(items, [])
        self.assertIn("unbekanntes Feld 'value'", out)

    def test_validate_command_accepts_repo_register(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = te.main(["validate", "--register", str(REGISTER), "--repo-root", str(REPO_ROOT)])
        self.assertEqual(code, te.EXIT_OK)
        self.assertIn("gültig", out.getvalue())


class WorkflowTests(unittest.TestCase):
    """Static checks of token-expiry.yml: it must never run on pull requests, and only the planning step sees PROJECT_TOKEN."""

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")

    def test_triggers_are_schedule_and_manual_only(self):
        on_block = self.text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertEqual(sorted(re.findall(r"^  ([a-z_]+):", on_block, flags=re.M)), ["schedule", "workflow_dispatch"])
        self.assertNotIn("pull_request", self.text)

    def test_project_token_only_in_planning_step(self):
        self.assertEqual(self.text.count("secrets."), 1)
        steps = re.split(r"^      - name: ", self.text, flags=re.M)[1:]
        holders = [step for step in steps if "secrets.PROJECT_TOKEN" in step]
        self.assertEqual(len(holders), 1)
        self.assertTrue(holders[0].startswith("Plan reminders from the register"))

    def test_no_job_level_env(self):
        self.assertIsNone(re.search(r"(?m)^    env:", self.text))

    def test_issue_step_uses_github_token(self):
        steps = re.split(r"^      - name: ", self.text, flags=re.M)[1:]
        issue_step = next(step for step in steps if step.startswith("Open reminder issues"))
        self.assertIn("GH_TOKEN: ${{ github.token }}", issue_step)
        self.assertIn("--label human-only", issue_step)


if __name__ == "__main__":
    unittest.main()
