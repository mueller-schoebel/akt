"""Tests for check_test_email_domains.py."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import check_test_email_domains as check

# Joined at runtime so that this file passes the check itself.
AT = "@"
REAL = "test" + ".de"


class UnreservedDomainsTest(unittest.TestCase):
    def test_reports_real_domains_also_in_templates(self):
        for local in ("admin", "admin-{slug}", "${name}", "***"):
            with self.subTest(local=local):
                self.assertEqual(
                    check.unreserved_domains(f"'{local}{AT}{REAL}'"), [REAL]
                )

    def test_accepts_reserved_domains(self):
        for domain in (
            "example.com",
            "a.Example.ORG",
            "x.example",
            "y.test",
            "z.invalid",
        ):
            with self.subTest(domain=domain):
                self.assertEqual(check.unreserved_domains(f"a{AT}{domain}"), [])

    def test_rejects_lookalikes(self):
        for domain in ("myexample.com", "example.com.de"):
            with self.subTest(domain=domain):
                self.assertEqual(check.unreserved_domains(f"a{AT}{domain}"), [domain])

    def test_ignores_url_credentials_and_decorators(self):
        self.assertEqual(check.unreserved_domains(f"'https://u:p{AT}{REAL}/x'"), [])
        self.assertEqual(check.unreserved_domains(f"{AT}pytest.mark.parametrize"), [])


class ViolationsTest(unittest.TestCase):
    def test_only_test_data_files_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = ["a_test.py", "b.test.tsx", "demo_seed.py", "app.py"]
            for name in names:
                (root / name).write_text(f"ok\nx{AT}{REAL}\n", encoding="utf-8")
            self.assertEqual(
                check.violations(root, names), [f"{n}:2: {REAL}" for n in names[:3]]
            )


if __name__ == "__main__":
    unittest.main()
