"""Tests for scripts/ci/check_suppressions.py (#26). Run: python3 -m unittest scripts/ci/check_suppressions_test.py"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_suppressions as gate


def keys(name, text):
    return Counter(key for _, key in gate.find(name, text))


class FindPythonTest(unittest.TestCase):
    def test_each_rule_counts(self):
        self.assertEqual(keys("a.py", "x = 1  # noqa: E501, F401 - why\n"), {"noqa:E501": 1, "noqa:F401": 1})

    def test_blanket_has_its_own_key(self):
        self.assertEqual(keys("a.py", "x = 1  # NOQA\ny = 2  #noqa - why\n"), {"noqa:*": 2})

    def test_file_level(self):
        text = "# ruff: noqa: E402 - why\n# flake8: noqa\n"
        self.assertEqual(keys("a.py", text), {"file-noqa:E402": 1, "file-noqa:*": 1})

    def test_type_and_security_directives(self):
        text = (
            "a = 1  # type: ignore[arg-type, misc]\n"
            "b = 1  # type:ignore\n"
            "c = 1  # pyright: ignore[reportFoo]\n"
            "d = 1  # nosec B105, B106 - why\n"
            "e = 1  # nosec\n"
            "f = 1  # nosemgrep: tenant-rule\n"
            "# pyright: reportGeneralTypeIssues=false\n"
            "# mypy: ignore-errors\n"
            "# pylint: disable=broad-except\n"
        )
        self.assertEqual(
            keys("a.py", text),
            {
                "type-ignore:arg-type": 1,
                "type-ignore:misc": 1,
                "type-ignore:*": 1,
                "pyright-ignore:reportFoo": 1,
                "nosec:B105": 1,
                "nosec:B106": 1,
                "nosec:*": 1,
                "nosemgrep:tenant-rule": 1,
                "pyright:reportGeneralTypeIssues=false": 1,
                "mypy:ignore-errors": 1,
                "pylint:broad-except": 1,
            },
        )

    def test_ruff_block_and_line_forms_and_short_nosem(self):
        text = (
            "# ruff: disable[F401, E501]\n"
            "# ruff: enable[F401, E501]\n"
            "import os  # ruff: ignore[F401]\n"
            "# ruff: file-ignore[F401]\n"
            "x = 1  # nosem\n"
        )
        self.assertEqual(
            keys("a.py", text),
            {
                "ruff-disable:F401": 1,
                "ruff-disable:E501": 1,
                "ruff-ignore:F401": 1,
                "ruff-file-ignore:F401": 1,
                "nosemgrep:*": 1,
            },
        )

    def test_second_directive_in_one_comment(self):
        self.assertEqual(keys("a.py", "x = 1  # note  # noqa: E501\n"), {"noqa:E501": 1})

    def test_strings_are_not_comments(self):
        self.assertEqual(keys("a.py", 'x = "# noqa"\n"""\n# type: ignore\n"""\n'), {})

    def test_unreadable_source_is_an_error(self):
        with self.assertRaises(gate.GateError):
            gate.find("a.py", 'x = """\n')


class FindTypeScriptTest(unittest.TestCase):
    def test_eslint_disable(self):
        text = (
            "// eslint-disable-next-line no-console, @typescript-eslint/no-explicit-any -- why\n"
            "a() // eslint-disable-line\n"
            "{/* eslint-disable react/jsx-key */}\n"
            "/* eslint-disable\n   no-alert,\n   no-var\n*/\n"
        )
        self.assertEqual(
            keys("a.tsx", text),
            {
                "eslint-disable-next-line:no-console": 1,
                "eslint-disable-next-line:@typescript-eslint/no-explicit-any": 1,
                "eslint-disable-line:*": 1,
                "eslint-disable:react/jsx-key": 1,
                "eslint-disable:no-alert": 1,
                "eslint-disable:no-var": 1,
            },
        )

    def test_inline_rule_config_ts_and_fallow(self):
        text = (
            '/* eslint no-console: "off", curly: 0, eqeqeq: error */\n'
            "// @ts-expect-error why\n"
            "/* @ts-nocheck */\n"
            "// @ts-ignore\n"
            "// fallow-ignore-next-line unused-export\n"
        )
        self.assertEqual(
            keys("a.ts", text),
            {
                "eslint-config:no-console": 1,
                "eslint-config:curly": 1,
                "ts-expect-error:*": 1,
                "ts-nocheck:*": 1,
                "ts-ignore:*": 1,
                "fallow-ignore-next-line:unused-export": 1,
            },
        )

    def test_doc_comment_opener_and_short_nosem(self):
        text = "/** @ts-ignore */\n// nosem: rule-a\n"
        self.assertEqual(keys("a.ts", text), {"ts-ignore:*": 1, "nosemgrep:rule-a": 1})

    def test_mention_without_comment_opener(self):
        self.assertEqual(keys("a.ts", "const s = 'eslint-disable @ts-ignore'\n"), {})


class GateTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.baseline = self.root / "baseline.json"
        self.write("a.py", "x = 1  # noqa: E501\n")
        self.seed({"a.py": {"noqa:E501": 1}})

    def write(self, name, text):
        (self.root / name).write_text(text)

    def seed(self, files):
        self.baseline.write_text(json.dumps({"files": files}))

    def stored(self):
        return json.loads(self.baseline.read_text())["files"]

    def check(self, *extra, files=("a.py",)):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = gate.main(["--root", str(self.root), "--baseline", str(self.baseline), *extra], files=list(files))
        return code, out.getvalue() + err.getvalue()

    def test_unchanged_passes_also_after_lines_shift(self):
        self.write("a.py", "\n\nx = 2  # noqa: E501 - other reason\n")
        self.assertEqual(self.check()[0], 0)

    def test_identical_second_occurrence_fails_and_names_the_lines(self):
        self.write("a.py", "x = 1  # noqa: E501\nx = 1  # noqa: E501\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("a.py: noqa:E501", out)
        self.assertIn("lines 1, 2", out)

    def test_new_file_fails(self):
        self.write("b.py", "y = 1  # type: ignore\n")
        self.assertEqual(self.check(files=("a.py", "b.py"))[0], 1)

    def test_swap_with_the_same_total_fails(self):
        self.write("a.py", "x = 1  # noqa: F401\n")
        self.assertEqual(self.check()[0], 1)

    def test_specific_to_blanket_fails(self):
        self.write("a.py", "x = 1  # noqa\n")
        self.assertEqual(self.check()[0], 1)

    def test_removed_suppression_must_be_locked_in(self):
        self.write("a.py", "x = 1\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("--update", out)
        self.assertEqual(self.check("--update")[0], 0)
        self.assertEqual(self.stored(), {})

    def test_deleted_file_is_stale(self):
        self.assertEqual(self.check(files=("b.py",))[0], 2)
        self.write("b.py", "")
        self.assertEqual(self.check(files=("b.py",))[0], 1)

    def test_update_never_adds(self):
        self.write("a.py", "x = 1  # noqa: F401\n")
        self.assertEqual(self.check("--update")[0], 1)
        self.assertEqual(self.stored(), {"a.py": {"noqa:E501": 1}})

    def test_malformed_or_missing_baseline(self):
        for content in ("[]", "{", '{"files": {"a.py": {"noqa:E501": "1"}}}'):
            self.baseline.write_text(content)
            self.assertEqual(self.check()[0], 2, content)
        self.baseline.unlink()
        self.assertEqual(self.check()[0], 2)

    def test_nothing_scanned_is_an_error(self):
        self.assertEqual(self.check(files=("notes.md",))[0], 2)


if __name__ == "__main__":
    unittest.main()
