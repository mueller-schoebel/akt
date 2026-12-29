import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_workflow_hardening as g

SHA = "a" * 40
# Built from two parts on purpose: the public export rewrites the literal ".github/workflows/deploy.yml" to the deploy
# template path (scripts/public/rewrite_references.py), which would make these cases test a path the rule never matches.
DEPLOY_WORKFLOW_PATH = "workflows/" "deploy.yml"
OK = f"""name: x
permissions:
  contents: read
jobs:
  j:
    steps:
      - uses: actions/checkout@{SHA} # v7
      - uses: ./.github/actions/local
      - uses: docker://alpine@sha256:{"b" * 64}
"""


class CheckTextTest(unittest.TestCase):
    def test_clean_workflow(self):
        self.assertEqual(g.check_text("w.yml", OK), [])

    def test_tag_pin_rejected(self):
        problems = g.check_text("w.yml", OK + "      - uses: actions/setup-node@v7\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("setup-node@v7", problems[0])

    def test_short_sha_and_branch_rejected(self):
        text = OK + "      - uses: a/b@abc1234\n      - uses: a/c@main\n"
        self.assertEqual(len(g.check_text("w.yml", text)), 2)

    def test_docker_tag_rejected(self):
        self.assertEqual(len(g.check_text("w.yml", OK + "      - uses: docker://alpine:3\n")), 1)

    def test_missing_permissions(self):
        text = OK.replace("permissions:\n  contents: read\n", "")
        self.assertEqual(g.check_text("w.yml", text), ["w.yml: missing top-level 'permissions:' block"])

    def test_job_level_permissions_do_not_count(self):
        text = "name: x\njobs:\n  j:\n    permissions:\n      contents: read\n    steps: []\n"
        self.assertEqual(len(g.check_text("w.yml", text)), 1)

    def test_empty_permissions_mapping_counts(self):
        self.assertEqual(g.check_text("w.yml", "permissions: {}\njobs: {}\n"), [])

    def test_commented_uses_ignored(self):
        self.assertEqual(g.check_text("w.yml", OK + "      # uses: a/b@v1\n"), [])

    def test_quoted_ref(self):
        self.assertEqual(len(g.check_text("w.yml", OK + "      - uses: 'a/b@v1'\n")), 1)


GUARDED = "${{ fromJSON(" + g.runner_guard("AUDIT_RUNNER") + ") }}"


def workflow(trigger: str, runs_on: str, name: str = "w.yml") -> list[str]:
    text = f"on:\n{trigger}\npermissions:\n  contents: read\njobs:\n  j:\n    runs-on: {runs_on}\n"
    return g.check_runners(name, text)


class RunnerRulesTest(unittest.TestCase):
    SCHEDULE = "  schedule:\n    - cron: '1 1 * * 1'\n  workflow_dispatch:"
    PR = "  pull_request:\n    branches: [dev]\n  schedule:\n    - cron: '1 1 * * 1'"

    def test_guard_requires_exact_audit_value(self):
        guard = g.runner_guard("AUDIT_RUNNER")
        self.assertIn("vars.AUDIT_RUNNER == '[\"self-hosted\",\"audit\"]'", guard)
        self.assertTrue(guard.endswith("|| '\"ubuntu-latest\"'"))

    def test_guarded_variable_allowed_even_with_pull_request(self):
        self.assertEqual(workflow(self.SCHEDULE, GUARDED), [])
        self.assertEqual(workflow(self.PR, GUARDED), [])

    def test_unguarded_variable_rejected(self):
        problems = workflow(self.SCHEDULE, "${{ fromJSON(vars.AUDIT_RUNNER || '\"ubuntu-latest\"') }}")
        self.assertEqual(len(problems), 1)
        self.assertIn("vars.AUDIT_RUNNER", problems[0])

    def test_unguarded_variable_rejected_any_case_and_bracket_form(self):
        self.assertEqual(len(workflow(self.SCHEDULE, "${{ fromJSON(vars.audit_runner) }}")), 1)
        self.assertEqual(len(workflow(self.SCHEDULE, "${{ fromJSON(vars['AUDIT_RUNNER']) }}")), 1)

    def test_second_unguarded_read_on_guarded_line_rejected(self):
        runs_on = GUARDED.replace(") }}", ") || vars.OTHER_RUNNER }}")
        self.assertEqual(len(workflow(self.SCHEDULE, runs_on)), 1)

    def test_guard_of_other_variable_does_not_count(self):
        runs_on = GUARDED.replace("vars.AUDIT_RUNNER", "vars.AUDIT_DOCKER_RUNNER", 1)
        self.assertTrue(workflow(self.SCHEDULE, runs_on))

    def test_guarded_reusable_input_allowed(self):
        text = (
            "on:\n  schedule:\n    - cron: '1 1 * * 1'\npermissions: {}\njobs:\n  d:\n"
            "    uses: ./.github/workflows/docker-checks.yml\n    with:\n"
            "      runner: ${{ " + g.runner_guard("AUDIT_DOCKER_RUNNER") + " }}\n"
        )
        self.assertEqual(g.check_runners("w.yml", text), [])

    def test_reusable_input_read_needs_input_guard(self):
        ok = "${{ fromJSON(" + g.INPUT_RUNNER_GUARD + ") }}"
        self.assertEqual(workflow("  workflow_call:", ok), [])
        bad = "${{ fromJSON(inputs.runner || '\"ubuntu-latest\"') }}"
        self.assertTrue(workflow("  workflow_call:", bad))

    def test_literal_self_hosted_rejected_with_pull_request(self):
        self.assertEqual(len(workflow(self.PR, "[self-hosted, audit]")), 1)
        self.assertEqual(len(workflow("  pull_request_target:", "Self-Hosted")), 1)

    def test_every_non_push_schedule_dispatch_trigger_is_untrusted(self):
        for trigger in ("workflow_run", "issue_comment", "pull_request_review", "workflow_call"):
            with self.subTest(trigger=trigger):
                self.assertEqual(len(workflow(f"  {trigger}:", "[self-hosted, audit]")), 1)

    def test_on_forms(self):
        for head in ("on: [push, pull_request]", "on: pull_request", '"on":\n  pull_request:',
                     "'on':\n  - push\n  - issue_comment", "on: {push: {}, workflow_run: {}}"):
            with self.subTest(head=head):
                text = f"{head}\npermissions: {{}}\njobs:\n  j:\n    runs-on: [self-hosted]\n"
                self.assertEqual(len(g.check_runners("w.yml", text)), 1)

    def test_self_hosted_via_matrix_rejected(self):
        text = (
            "on:\n  pull_request:\npermissions: {}\njobs:\n  j:\n    strategy:\n      matrix:\n"
            "        os: [self-hosted]\n    runs-on: ${{ matrix.os }}\n"
        )
        self.assertEqual(len(g.check_runners("w.yml", text)), 1)

    def test_dynamic_runner_rejected_with_untrusted_trigger(self):
        for runs_on in ("${{ vars.SOME_LABEL }}", "${{ needs.a.outputs.runner }}",
                        "${{ fromJSON(inputs.labels) }}"):
            with self.subTest(runs_on=runs_on):
                self.assertTrue(workflow(self.PR, runs_on))
        self.assertEqual(workflow(self.PR, "${{ matrix.os }}"), [])
        self.assertEqual(workflow(self.SCHEDULE, "${{ vars.SOME_LABEL }}"), [])

    def test_runner_group_form_rejected_with_untrusted_trigger(self):
        block = "\n      group: home\n      labels: [audit]"
        self.assertEqual(len(workflow(self.PR, block)), 1)
        self.assertEqual(workflow(self.SCHEDULE, block), [])

    def test_self_hosted_runner_input_rejected_with_pull_request(self):
        text = (
            "on:\n  pull_request:\npermissions: {}\njobs:\n  d:\n"
            "    uses: ./.github/workflows/docker-checks.yml\n    with:\n"
            "      runner: '[\"self-hosted\",\"audit\"]'\n"
        )
        self.assertEqual(len(g.check_runners("w.yml", text)), 1)

    def test_harmless_self_hosted_mentions_ignored(self):
        text = (
            "on:\n  workflow_call:\n    inputs:\n      runner:\n"
            "        description: 'e.g. [\"self-hosted\",\"audit\"]'\npermissions: {}\njobs:\n  j:\n"
            "    runs-on: ${{ fromJSON(" + g.INPUT_RUNNER_GUARD + ") }}\n    steps:\n"
            "      - if: runner.environment == 'self-hosted'\n        run: true\n"
            "      # never on self-hosted\n"
        )
        self.assertEqual(g.check_runners("w.yml", text), [])

    def test_literal_self_hosted_allowed_with_trusted_triggers_only(self):
        self.assertEqual(workflow(self.SCHEDULE, "[self-hosted, audit]"), [])

    def test_deploy_workflow_run_exception(self):
        self.assertEqual(workflow("  workflow_run:", "[self-hosted, prod]", name="deploy.yml"), [])
        self.assertTrue(workflow(self.PR, "[self-hosted, prod]", name="deploy.yml"))

    def test_deploy_workflow_is_called_only_by_the_manual_public_deploy(self):
        def call(trigger, name, uses=f"uses: ./.github/{DEPLOY_WORKFLOW_PATH}"):
            return g.check_runners(name, f"on:\n{trigger}\npermissions: {{}}\njobs:\n  d:\n    {uses}\n")

        remote = f"uses: a/b/.github/{DEPLOY_WORKFLOW_PATH}@{SHA}"
        self.assertEqual(call("  workflow_dispatch:", "deploy-from-public.yml"), [])
        self.assertEqual(len(call("  workflow_dispatch:", "other.yml")), 1)
        self.assertEqual(len(call("  pull_request:", "other.yml")), 1)
        self.assertEqual(len(call("  workflow_dispatch:", "other.yml", remote)), 1)
        for extra in ("push", "schedule", "workflow_run", "workflow_call", "pull_request"):
            with self.subTest(extra=extra):
                self.assertEqual(len(call(f"  workflow_dispatch:\n  {extra}:", "deploy-from-public.yml")), 1)
        self.assertEqual(workflow("  workflow_call:", "[self-hosted, prod]", name="deploy.yml"), [])
        self.assertEqual(workflow("  workflow_dispatch:", "[self-hosted, prod]", name="deploy-from-public.yml"), [])
        for trigger in ("push", "schedule", "pull_request"):
            with self.subTest(trigger=trigger):
                self.assertTrue(workflow(f"  {trigger}:", "[self-hosted, prod]", name="deploy-from-public.yml"))

    def test_prod_label_rejected_outside_deploy_any_case(self):
        self.assertEqual(len(workflow(self.SCHEDULE, "[self-hosted, PROD]")), 1)
        block = "\n      - self-hosted\n      - prod"
        self.assertEqual(len(workflow(self.SCHEDULE, block)), 1)

    def test_production_word_is_not_the_prod_label(self):
        self.assertEqual(workflow(self.SCHEDULE, "production-box"), [])


class PackageWriteTest(unittest.TestCase):
    BODY = "permissions:\n  contents: read\njobs:\n  a:\n    permissions:\n      packages: write # push\n"

    def check(self, on, name="publish-images.yml"):
        return g.check_packages(name, f"on:\n{on}\n{self.BODY}")

    def test_publisher_may_only_run_on_push_to_main(self):
        push_main = "  push:\n    branches: [main]\n"
        self.assertEqual(self.check("  # why\n" + push_main), [])
        for on in (
            push_main + "  workflow_dispatch:\n",
            push_main + "  pull_request:\n",
            push_main + "    tags: ['v*']\n",
            "  push:\n    branches: [main, dev]\n",
            "  push:\n",
            "  workflow_run:\n    workflows: [CI Pipeline]\n",
        ):
            with self.subTest(on):
                self.assertEqual(len(self.check(on)), 1)

    def test_no_other_workflow_may_write_packages(self):
        push_main = "  push:\n    branches: [main]\n"
        self.assertEqual(len(self.check(push_main, "other.yml")), 1)
        self.assertEqual(len(g.check_packages("other.yml", "on: push\npermissions: write-all\n")), 1)
        self.assertEqual(g.check_packages("other.yml", "on: push\npermissions:\n  packages: read\n"), [])


class NeedsChainTest(unittest.TestCase):
    """#172: the implicit success() looks at the whole needs chain, not only at the direct needs."""

    TESTS_YML = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "tests.yml"

    def chain(self, needs="needs: [summary]", condition="", summary_if="if: always()"):
        text = (
            "jobs:\n"
            "  optional:\n    if: github.event_name == 'push'\n    steps: []\n"
            f"  summary:\n    needs:\n      [\n        optional, # comment\n      ]\n    {summary_if}\n    steps: []\n"
            f"  proof:\n    {needs}\n    {condition}\n    steps:\n      - run: x\n        if: always()\n"
        )
        return g.check_needs_chain("w.yml", text)

    def test_dependent_of_always_job_without_status_function_rejected(self):
        for condition in ("", "if: needs.summary.result == 'success'", "if: success()", "# if: always()"):
            with self.subTest(condition=condition):
                problems = self.chain(condition=condition)
                self.assertEqual(len(problems), 1)
                self.assertIn("'proof' needs 'summary'", problems[0])

    def test_every_needs_form_is_read(self):
        for needs in ("needs: summary", "needs: [optional, summary]", "needs:\n      - summary", "needs:\n    - summary"):
            with self.subTest(needs=needs):
                self.assertEqual(len(self.chain(needs=needs)), 1)

    def test_status_function_accepted(self):
        for condition in ("if: ${{ !cancelled() && true }}", "if: always()", "if: >-\n      !cancelled() &&\n      true"):
            with self.subTest(condition=condition):
                self.assertEqual(self.chain(condition=condition), [])

    def test_plain_chain_accepted(self):
        self.assertEqual(self.chain(summary_if="if: github.event_name == 'push'"), [])

    def test_indirect_dependent_rejected(self):
        text = (
            "jobs:\n  a:\n    if: always()\n  b:\n    needs: a\n    if: ${{ !cancelled() }}\n"
            "  c:\n    needs: d\n  d:\n    needs: b\n"
        )
        self.assertEqual(len(g.check_needs_chain("w.yml", text)), 2)

    def test_real_workflow_without_the_status_function_is_rejected(self):
        text = self.TESTS_YML.read_text(encoding="utf-8")
        self.assertEqual(g.check_needs_chain("tests.yml", text), [])
        self.assertEqual(text.count("!cancelled() &&"), 1)
        problems = g.check_needs_chain("tests.yml", text.replace("!cancelled() &&", ""))
        self.assertEqual(len(problems), 1)
        self.assertIn("'full-suite-verified' needs 'ci-status'", problems[0])

    def test_release_proof_keeps_every_condition(self):
        # !cancelled() switches off the implicit success(), so each condition must be stated.
        condition = g._jobs(self.TESTS_YML.read_text(encoding="utf-8"))["full-suite-verified"]["if"]
        self.assertEqual(
            " ".join(condition.split()),
            ">- !cancelled() && github.event_name == 'pull_request' && github.base_ref == 'main'"
            " && needs.gate.outputs.run-full-suite == 'true' && needs.ci-status.result == 'success'",
        )


class CheckDirTest(unittest.TestCase):
    def test_dir_and_repo_workflows(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(g.check_dir(Path(d))), 1)  # nothing found
            (Path(d) / "a.yml").write_text(OK)
            self.assertEqual(g.check_dir(Path(d)), [])

    def test_composite_actions_need_pins_but_no_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            workflows = Path(d) / "workflows"
            action = Path(d) / "actions" / "setup" / "action.yml"
            workflows.mkdir()
            action.parent.mkdir(parents=True)
            (workflows / "a.yml").write_text(OK)
            action.write_text(f"runs:\n  steps:\n    - uses: a/b@{SHA} # v1\n")
            self.assertEqual(g.check_dir(workflows), [])
            action.write_text("runs:\n  steps:\n    - uses: a/b@v1\n")
            self.assertEqual(
                g.check_dir(workflows), ["actions/setup/action.yml:3: 'a/b@v1' is not pinned to a 40-hex commit SHA"]
            )

    def test_repo_workflows_are_hardened(self):
        root = Path(__file__).resolve().parents[2] / ".github" / "workflows"
        self.assertEqual(g.check_dir(root), [])


if __name__ == "__main__":
    unittest.main()
