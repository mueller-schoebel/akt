"""Tests for scripts/release/release_briefing.py (pure functions, fixture data, no network).

Run: python3 -m unittest scripts/release/release_briefing_test.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_briefing as rb

REPO = "MaxNize/AdventskalenderTombola"


def pr(
    number: int,
    title: str,
    paths: tuple[str, ...] = (),
    body: str = "",
    add: int = 10,
    dele: int = 2,
):
    return rb.PullRequest(
        number=number,
        title=title,
        additions=add,
        deletions=dele,
        changed_files=len(paths),
        body=body,
        paths=paths,
    )


class ParseTest(unittest.TestCase):
    def test_pr_numbers_come_from_merge_subjects_only_unique_and_sorted(self):
        subjects = [
            "Merge pull request #812 from MaxNize/feat/x",
            "Merge branch 'main' into dev",
            "Merge pull request #805 from MaxNize/fix/y",
            "Merge pull request #812 from MaxNize/feat/x",
        ]
        self.assertEqual(rb.parse_pr_numbers(subjects), [805, 812])
        self.assertEqual(rb.count_unlabeled_merges(subjects), 1)

    def test_references_are_normalised_and_deduplicated(self):
        body = "Closes #5\nRefs #6, fixes #5 und Resolves #7\nRefs #6"
        self.assertEqual(
            rb.extract_references(body), ["Closes #5", "Refs #6", "Closes #7"]
        )

    def test_references_empty_body(self):
        self.assertEqual(rb.extract_references(""), [])

    def test_new_migration_files_filters_revision_files(self):
        added = [
            "App/Backend/migrations/versions/b5d2f8a1c364_split.py",
            "App/Backend/migrations/env.py",
            "Docs/x.md",
        ]
        self.assertEqual(
            rb.new_migration_files(added),
            ("App/Backend/migrations/versions/b5d2f8a1c364_split.py",),
        )


class ClassifyTest(unittest.TestCase):
    def test_migration_wins_over_auth_title(self):
        item = pr(
            1,
            "feat(auth): new permission model",
            ("App/Backend/migrations/versions/x.py",),
        )
        self.assertEqual(rb.classify(item), "A")

    def test_auth_by_title_is_case_insensitive_and_german_datenschutz_counts(self):
        self.assertEqual(rb.classify(pr(2, "Datenschutz: Hinweis im Footer")), "B")
        self.assertEqual(rb.classify(pr(3, "fix(JWT): refresh race")), "B")

    def test_auth_by_path(self):
        self.assertEqual(
            rb.classify(
                pr(4, "chore: move", ("App/Backend/app/core/auth/helpers.py",))
            ),
            "B",
        )

    def test_ci_deploy_infra_by_path_and_title(self):
        self.assertEqual(
            rb.classify(pr(5, "chore(ops): bump", (".github/deploy.yml.template",))),
            "C",
        )
        self.assertEqual(
            rb.classify(pr(6, "fix: Dockerfile cache", ("App/Frontend/Dockerfile",))),
            "C",
        )
        self.assertEqual(
            rb.classify(pr(7, "chore: Caddy header", ("App/Caddyfile",))), "C"
        )
        self.assertEqual(rb.classify(pr(8, "fix(release): deploy snapshot")), "C")

    def test_app_code_by_path_prefix(self):
        self.assertEqual(
            rb.classify(
                pr(9, "feat(items): filter", ("App/Frontend/src/screens/X.tsx",))
            ),
            "D",
        )
        self.assertEqual(
            rb.classify(
                pr(10, "feat(api): endpoint", ("App/Backend/app/features/x.py",))
            ),
            "D",
        )

    def test_everything_else_is_docs_and_tooling(self):
        self.assertEqual(
            rb.classify(pr(11, "docs(ops): note", ("Docs/documentation/ops/x.md",))),
            "E",
        )
        self.assertEqual(rb.classify(pr(12, "chore: no files")), "E")

    def test_group_prs_keeps_order_and_covers_all_groups(self):
        grouped = rb.group_prs(
            [
                pr(1, "feat: a", ("App/Frontend/src/a.tsx",)),
                pr(2, "docs: b", ("Docs/b.md",)),
                pr(3, "feat: c", ("App/Frontend/src/c.tsx",)),
            ]
        )
        self.assertEqual([p.number for p in grouped["D"]], [1, 3])
        self.assertEqual([p.number for p in grouped["E"]], [2])
        self.assertEqual(set(grouped), {"A", "B", "C", "D", "E"})


class DeploymentVerdictTest(unittest.TestCase):
    def test_no_deployment(self):
        self.assertTrue(rb.deployment_verdict([]).startswith("nein"))

    def test_any_success_is_enough(self):
        self.assertEqual(
            rb.deployment_verdict([(10, "failure"), (11, "success")]),
            "ja (Deployment 11)",
        )

    def test_no_success_lists_states(self):
        self.assertEqual(
            rb.deployment_verdict([(10, "pending")]),
            "nein (Deployments ohne Erfolg: 10: pending)",
        )

    def test_api_failure_is_reported_as_unknown_not_raised(self):
        import subprocess

        def boom(_args):
            raise subprocess.CalledProcessError(1, ["gh"], stderr="no auth")

        self.assertEqual(
            rb.deployment_status_from_api(REPO, "a" * 40, boom),
            "unbekannt (gh-Abfrage fehlgeschlagen)",
        )

    def test_api_answers_are_turned_into_verdict(self):
        answers = {"ids": "10\n11\n", "state10": "failure", "state11": "success"}

        def fake(args):
            if "--paginate" in args:
                return answers["ids"]
            return (
                answers["state11"] + "\n"
                if "/11/" in args[0]
                else answers["state10"] + "\n"
            )

        self.assertEqual(
            rb.deployment_status_from_api(REPO, "a" * 40, fake), "ja (Deployment 11)"
        )


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.prs = [
            pr(
                801,
                "feat(db): add permission split | read/write",
                ("App/Backend/migrations/versions/b5.py",),
                body="Closes #770\nRefs #771",
                add=120,
                dele=30,
            ),
            pr(
                802,
                "fix(auth): refresh race",
                ("App/Backend/app/features/membership/auth/x.py",),
                add=4,
                dele=1,
            ),
            pr(
                803,
                "docs(ops): playbook",
                ("Docs/documentation/ops/x.md",),
                add=5,
                dele=0,
            ),
        ]
        self.head = rb.BriefingHead(
            base="origin/main",
            head="origin/dev",
            head_sha="c" * 40,
            commit_count=7,
            pr_count=3,
            unlabeled_merge_count=1,
            file_count=9,
            new_migrations=("App/Backend/migrations/versions/b5.py",),
            test_deployment="nein (kein Deployment auf test für diesen SHA)",
        )

    def test_header_has_counts_sha_migrations_and_closing_issues(self):
        text = rb.render_briefing(self.head, self.prs, REPO)
        self.assertIn("- Commits: 7 · PRs: 3 · geänderte Dateien: 9", text)
        self.assertIn("- Head-SHA `origin/dev`: `" + "c" * 40 + "`", text)
        self.assertIn(
            "- Neue Migrationen: `App/Backend/migrations/versions/b5.py`", text
        )
        self.assertIn("- Issues, die mit dem Release schließen (Closes): #770", text)

    def test_groups_have_headings_with_counts_and_line_sums(self):
        text = rb.render_briefing(self.head, self.prs, REPO)
        self.assertIn("## A · Migrationen (1 PRs, 150 Zeilen: +120 / -30)", text)
        self.assertIn("## B · Security / Auth (1 PRs, 5 Zeilen: +4 / -1)", text)
        self.assertIn(
            "## C · CI / Deploy / Infrastruktur (0 PRs, 0 Zeilen: +0 / -0)", text
        )
        self.assertIn("_Keine PRs in dieser Gruppe._", text)

    def test_rows_have_checkbox_link_escaped_title_and_references(self):
        text = rb.render_briefing(self.head, self.prs, REPO)
        self.assertIn(
            "| [ ] | [#801](https://github.com/MaxNize/AdventskalenderTombola/pull/801) | "
            "feat(db): add permission split \\| read/write | +120 / -30 (1 Dateien) | Closes #770, Refs #771 |",
            text,
        )
        self.assertIn("| [ ] | [#803]", text)

    def test_groups_appear_in_risk_order(self):
        text = rb.render_briefing(self.head, self.prs, REPO)
        positions = [text.index(f"## {key} ·") for key in "ABCDE"]
        self.assertEqual(positions, sorted(positions))


if __name__ == "__main__":
    unittest.main()
