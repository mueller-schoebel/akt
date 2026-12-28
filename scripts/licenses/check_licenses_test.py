"""Unit tests for scripts/licenses/check_licenses.py (run: python3 -m unittest scripts/licenses/check_licenses_test.py)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_licenses as gate  # noqa: E402

POLICY = gate.Policy.load(gate.DEFAULT_POLICY)


def verdict(text: str) -> str:
    return gate.evaluate(text, POLICY)


class EvaluateTest(unittest.TestCase):
    def test_allowed_single_licence(self) -> None:
        self.assertEqual(verdict("MIT"), "allowed")
        self.assertEqual(verdict("Apache 2.0"), "allowed")
        self.assertEqual(verdict("BSD-2-Clause"), "allowed")

    def test_or_picks_most_favourable_branch(self) -> None:
        self.assertEqual(verdict("(MIT OR Apache-2.0)"), "allowed")
        self.assertEqual(verdict("(LGPL-3.0 OR MIT)"), "allowed")
        self.assertEqual(verdict("Apache-2.0 OR BSD-3-Clause"), "allowed")

    def test_and_requires_every_part(self) -> None:
        self.assertEqual(verdict("MIT AND ISC AND BSD-3-Clause"), "allowed")
        self.assertEqual(verdict("Apache-2.0 AND MIT"), "allowed")
        self.assertEqual(verdict("MIT AND LGPL-3.0-only"), "denied")

    def test_semicolon_means_every_metadata_source_must_pass(self) -> None:
        self.assertEqual(verdict("MIT; MIT License"), "allowed")
        self.assertEqual(verdict("PSFL; Python Software Foundation License"), "allowed")
        self.assertEqual(
            verdict("BSD; BSD License; Other/Proprietary License"), "unknown"
        )

    def test_copyleft_is_denied(self) -> None:
        self.assertEqual(verdict("LGPL-3.0-only"), "denied")
        self.assertEqual(verdict("GPL-2.0-only"), "denied")
        self.assertEqual(verdict("AGPL-3.0-or-later"), "denied")
        self.assertEqual(
            verdict("GNU Library or Lesser General Public License (LGPL)"), "denied"
        )
        self.assertEqual(
            verdict(
                "GNU Library or Lesser General Public License (LGPL); LGPL with exceptions"
            ),
            "denied",
        )

    def test_phrases_with_parentheses_stay_whole(self) -> None:
        self.assertEqual(verdict("The Unlicense (Unlicense); Unlicense"), "allowed")
        self.assertEqual(
            verdict("MPL-2.0; Mozilla Public License 2.0 (MPL 2.0)"), "conditional"
        )

    def test_conditional_licences(self) -> None:
        self.assertEqual(verdict("MPL-2.0"), "conditional")
        self.assertEqual(verdict("CC-BY-4.0"), "conditional")
        self.assertEqual(verdict("BSD License"), "conditional")

    def test_unknown_and_malformed(self) -> None:
        self.assertEqual(verdict("UNKNOWN"), "unknown")
        self.assertEqual(verdict("UNLICENSED"), "unknown")
        self.assertEqual(verdict(""), "unknown")
        self.assertEqual(verdict("Other/Proprietary License"), "unknown")
        self.assertEqual(verdict("CC-BY-3.0"), "unknown")
        self.assertEqual(verdict("Apache*"), "unknown")
        self.assertEqual(verdict("(MIT"), "unknown")
        self.assertEqual(verdict("MIT)"), "unknown")

    def test_denied_wins_over_allowed_in_and(self) -> None:
        self.assertEqual(verdict("MIT AND GPL-2.0"), "denied")
        self.assertEqual(verdict("MIT AND Other/Proprietary License"), "unknown")


class ParseInputTest(unittest.TestCase):
    def write_json(self, directory: str, name: str, data: object) -> Path:
        path = Path(directory) / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_load_python_reads_pip_licenses_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write_json(
                tmp,
                "py.json",
                [{"Name": "Flask", "Version": "3.1.0", "License": "BSD License"}],
            )
            packages = gate.load_python(path)
        self.assertEqual(
            packages, [gate.Package("python", "Flask", "3.1.0", "BSD License")]
        )

    def test_load_npm_splits_scoped_names_and_joins_license_lists(self) -> None:
        data = {
            "@axe-core/playwright@4.14.0": {"licenses": "MPL-2.0"},
            "type-fest@4.41.0": {"licenses": ["MIT", "CC0-1.0"]},
            "broken@1.0.0": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write_json(tmp, "npm.json", data)
            packages = {p.name: p for p in gate.load_npm(path)}
        self.assertEqual(packages["@axe-core/playwright"].version, "4.14.0")
        self.assertEqual(packages["type-fest"].license, "MIT; CC0-1.0")
        self.assertEqual(packages["broken"].license, "UNKNOWN")


class CheckTest(unittest.TestCase):
    def test_own_packages_are_not_checked(self) -> None:
        packages = [gate.Package("npm", "frontend", "3.5.0", "UNLICENSED")]
        self.assertEqual(gate.check(packages, POLICY), [])

    def test_error_and_warning_levels(self) -> None:
        packages = [
            gate.Package(
                "python",
                "unlisted-lgpl-lib",
                "1.0.2",
                "GNU Library or Lesser General Public License (LGPL)",
            ),
            gate.Package("python", "certifi", "1", "MPL-2.0"),
            gate.Package("python", "flask", "3", "MIT"),
        ]
        findings = {
            pkg.name: (level, message)
            for pkg, level, message in gate.check(packages, POLICY)
        }
        self.assertEqual(set(findings), {"unlisted-lgpl-lib", "certifi"})
        self.assertEqual(findings["unlisted-lgpl-lib"][0], "error")
        self.assertIn("denied", findings["unlisted-lgpl-lib"][1])
        self.assertEqual(findings["certifi"][0], "warning")

    def test_exception_with_reason_turns_error_into_warning(self) -> None:
        policy = gate.Policy(
            allowed=POLICY.allowed,
            conditional=POLICY.conditional,
            aliases=POLICY.aliases,
            own=POLICY.own,
            exceptions={
                ("python", "pillow", "MIT-CMU"): "reviewed: HPND-style, see NOTICE"
            },
        )
        findings = gate.check(
            [gate.Package("python", "pillow", "13", "MIT-CMU")], policy
        )
        self.assertEqual(
            [(level, pkg.name) for pkg, level, _ in findings], [("warning", "pillow")]
        )

    def test_exception_without_reason_is_a_policy_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = json.loads(gate.DEFAULT_POLICY.read_text(encoding="utf-8"))
            raw["exceptions"] = [
                {
                    "ecosystem": "python",
                    "name": "x",
                    "license": "MIT-CMU",
                    "reason": " ",
                }
            ]
            path = Path(tmp) / "policy.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(gate.PolicyError):
                gate.Policy.load(path)

    def test_exception_without_review_date_is_a_policy_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for reviewed in ("", "27.12.2026", "2026-12"):
                raw = json.loads(gate.DEFAULT_POLICY.read_text(encoding="utf-8"))
                raw["exceptions"] = [
                    {
                        "ecosystem": "python",
                        "name": "x",
                        "license": "MIT-CMU",
                        "reason": "ok",
                        "reviewed": reviewed,
                    }
                ]
                path = Path(tmp) / "policy.json"
                path.write_text(json.dumps(raw), encoding="utf-8")
                with (
                    self.subTest(reviewed=reviewed),
                    self.assertRaises(gate.PolicyError),
                ):
                    gate.Policy.load(path)


class PolicyDecisionTest(unittest.TestCase):
    """Pins the maintainer decisions on #1154 against the shipped policy file."""

    def test_allowlist_additions_for_shipped_fonts_and_pillow(self) -> None:
        self.assertEqual(verdict("MIT-CMU"), "allowed")
        self.assertEqual(verdict("OFL-1.1"), "allowed")

    def test_dev_only_licences_are_exceptions_not_classes(self) -> None:
        self.assertEqual(verdict("Artistic-2.0"), "unknown")
        self.assertEqual(verdict("CC-BY-3.0"), "unknown")
        npm_dev = gate.Package("npm", "npm", "11.19.0", "Artistic-2.0")
        spdx = gate.Package("npm", "spdx-exceptions", "2.5.0", "CC-BY-3.0")
        other = gate.Package("npm", "some-runtime-lib", "1.0.0", "Artistic-2.0")
        self.assertEqual(
            [lvl for _, lvl, _ in gate.check([npm_dev, spdx], POLICY)],
            ["warning", "warning"],
        )
        self.assertEqual([lvl for _, lvl, _ in gate.check([other], POLICY)], ["error"])

    def test_lgpl_is_excepted_per_package_only(self) -> None:
        lgpl = "GNU Library or Lesser General Public License (LGPL)"
        self.assertEqual(verdict(lgpl), "denied")
        self.assertEqual(verdict("LGPL-3.0-only"), "denied")
        listed = gate.Package("python", "clamd", "1.0.2", lgpl)
        unlisted = gate.Package("python", "some-other-lgpl", "1.0", lgpl)
        self.assertEqual(
            [lvl for _, lvl, _ in gate.check([listed], POLICY)], ["warning"]
        )
        self.assertEqual(
            [lvl for _, lvl, _ in gate.check([unlisted], POLICY)], ["error"]
        )

    def test_qrcode_exception_matches_reported_metadata_only(self) -> None:
        reported = "BSD; BSD License; Other/Proprietary License"
        self.assertEqual(
            [
                lvl
                for _, lvl, _ in gate.check(
                    [gate.Package("python", "qrcode", "8.2", reported)], POLICY
                )
            ],
            ["warning"],
        )
        self.assertEqual(
            [
                lvl
                for _, lvl, _ in gate.check(
                    [
                        gate.Package(
                            "python", "qrcode", "9.0", "Other/Proprietary License"
                        )
                    ],
                    POLICY,
                )
            ],
            ["error"],
        )

    def test_sentry_exception_is_per_package(self) -> None:
        sentry = gate.Package("npm", "sentry", "0.50.0", "Apache*")
        other = gate.Package("npm", "some-other-tool", "1.0.0", "Apache*")
        self.assertEqual(
            [lvl for _, lvl, _ in gate.check([sentry], POLICY)], ["warning"]
        )
        self.assertEqual([lvl for _, lvl, _ in gate.check([other], POLICY)], ["error"])

    def test_known_inventory_after_review_has_no_errors(self) -> None:
        # Inventory from the first local run of the gate (2026-12-27), before the review.
        inventory = [
            gate.Package("npm", "@fontsource/inter", "5.3.0", "OFL-1.1"),
            gate.Package("npm", "@fontsource/space-grotesk", "5.3.0", "OFL-1.1"),
            gate.Package("npm", "npm", "11.19.0", "Artistic-2.0"),
            gate.Package("npm", "sentry", "0.50.0", "Apache*"),
            gate.Package("npm", "spdx-exceptions", "2.5.0", "CC-BY-3.0"),
            gate.Package(
                "python",
                "clamd",
                "1.0.2",
                "GNU Library or Lesser General Public License (LGPL)",
            ),
            gate.Package("python", "pillow", "13.0.0", "MIT-CMU"),
            gate.Package("python", "psycopg", "3.3.6", "LGPL-3.0-only"),
            gate.Package("python", "psycopg-binary", "3.3.6", "LGPL-3.0-only"),
            gate.Package(
                "python",
                "psycopg2-binary",
                "2.9.13",
                "GNU Library or Lesser General Public License (LGPL); LGPL with exceptions",
            ),
            gate.Package(
                "python", "qrcode", "8.2", "BSD; BSD License; Other/Proprietary License"
            ),
        ]
        errors = [
            pkg.name for pkg, lvl, _ in gate.check(inventory, POLICY) if lvl == "error"
        ]
        self.assertEqual(errors, [])


class MainTest(unittest.TestCase):
    def test_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp) / "clean.json"
            clean.write_text(
                json.dumps([{"Name": "a", "Version": "1", "License": "MIT"}]),
                encoding="utf-8",
            )
            dirty = Path(tmp) / "dirty.json"
            dirty.write_text(
                json.dumps([{"Name": "b", "Version": "1", "License": "AGPL-3.0-only"}]),
                encoding="utf-8",
            )
            broken = Path(tmp) / "broken.json"
            broken.write_text("{not json", encoding="utf-8")
            summary = Path(tmp) / "summary.md"
            quiet = io.StringIO()
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                self.assertEqual(gate.main(["--python", str(clean)]), 0)
                self.assertEqual(
                    gate.main(["--python", str(dirty), "--summary", str(summary)]), 1
                )
                self.assertEqual(gate.main(["--python", str(broken)]), 2)
                self.assertEqual(
                    gate.main(
                        [
                            "--policy",
                            str(Path(tmp) / "missing.json"),
                            "--python",
                            str(clean),
                        ]
                    ),
                    2,
                )
            self.assertIn("error", summary.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
