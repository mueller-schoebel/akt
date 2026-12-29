"""AT-247 / #933 guard: GitHub Actions workflows must be pinned, least-privilege
and must not send untrusted code to self-hosted runners.

Stdlib only (runs before any dependency install). For every
``.github/workflows/*.yml`` it fails when

* a ``uses:`` reference is not pinned to a full 40-hex commit SHA (local
  ``./`` actions/reusable workflows and ``docker://...@sha256:<digest>`` are
  exempt),
* the workflow has no top-level ``permissions:`` block (the repo default
  token would apply),
* a runner variable (``vars.<...RUNNER...>`` or ``vars['...RUNNER...']``, any
  case) is read anywhere except through the canonical guard
  :func:`runner_guard` (trusted event on main/dev AND the variable equals
  :data:`AUDIT_RUNNER_VALUE`, otherwise ``ubuntu-latest``), or the reusable
  input ``runner`` is read except through :data:`INPUT_RUNNER_GUARD`,
* a workflow with an untrusted trigger (anything except push, schedule and
  workflow_dispatch: pull_request*, workflow_run, issue_comment,
  workflow_call, ...; per-file exceptions in :data:`TRUSTED_TRIGGER_EXCEPTIONS`)
  names ``self-hosted`` anywhere (matrix, env, runner input, ...), or has a
  ``runs-on``/``runner:`` value that is dynamic (``${{ }}`` other than
  ``matrix.*`` or a canonical guard) or uses the runner-group form,
* a ``runs-on``/``runner:`` value targets the ``prod`` label (any case)
  outside :data:`PROD_RUNNER_ALLOWED`, or
* a workflow calls the deploy workflow (``uses:`` of deploy.yml) without being
  listed in :data:`DEPLOY_CALLERS`, or
* a workflow in :data:`DEPLOY_CALLERS` has any trigger other than
  workflow_dispatch, or
* a workflow outside :data:`PACKAGE_PUBLISHERS` may write packages, or a publisher
  has any trigger other than a push to ``main`` (#72: the packages are public and get
  deployed, so nothing from a PR branch may reach the registry), or
* a job needs, directly or not, a job that runs despite skipped jobs (``always()``,
  ``!cancelled()``, ``failure()`` in its ``if:``) but has no such function itself (#172,
  :func:`check_needs_chain`).

Composite actions (``.github/actions/**/action.yml``, next to the workflow
directory) get the SHA-pin check too (#29).

This is a check against *mistakes*. It runs from the PR's own checkout, so a
malicious PR can change it; the protection against hostile PRs is GitHub-side
configuration (the private operations documentation).

Usage: ``python3 scripts/ci/check_workflow_hardening.py [workflow_dir]``
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

USES_RE = re.compile(r"^\s*(?:-\s+)?uses:\s*(?P<ref>[^\s#]+)")
SHA_RE = re.compile(r"@[0-9a-f]{40}$")
DOCKER_DIGEST_RE = re.compile(r"^docker://\S+@sha256:[0-9a-f]{64}$")
TOP_PERMISSIONS_RE = re.compile(r"^permissions\s*:")
VAR_READ_RE = re.compile(
    r"\bvars\s*(?:\.\s*(?P<dot>[A-Za-z0-9_]+)|\[\s*['\"](?P<key>[^'\"]+)['\"]\s*\])"
)
INPUT_RUNNER_RE = re.compile(r"\binputs\s*(?:\.\s*runner\b|\[\s*['\"]runner['\"]\s*\])", re.IGNORECASE)
RUNS_ON_RE = re.compile(r"^(?P<indent>\s*)runs-on\s*:\s*(?P<value>.*)$")
# `with: runner: ...` passes a runner to a reusable workflow (docker-checks.yml).
RUNNER_INPUT_RE = re.compile(r"^(?P<indent>\s*)runner\s*:\s*(?P<value>.*)$")
LIST_ITEM_RE = re.compile(r"^(?P<indent>\s*)-\s*(?P<value>.*)$")
ON_RE = re.compile(r"""^(?:on|"on"|'on'|true)\s*:\s*(?P<inline>.*)$""")
KEY_RE = re.compile(r"""^\s*(?:-\s*)?['"]?(?P<key>[A-Za-z_][\w-]*)['"]?\s*(?::|$)""")
EXPR_RE = re.compile(r"\$\{\{(?P<body>.*?)\}\}")
# Allowed expression bodies in an untrusted runs-on: a matrix value, or what
# is left of `fromJSON(<canonical guard>)` once the guard is stripped.
STATIC_EXPR_RE = re.compile(r"^\s*(?:matrix\.[\w.-]+|fromJSON\(\s*\))?\s*$")
PROD_LABEL_RE = re.compile(r"(?<![\w-])prod(?![\w-])", re.IGNORECASE)
SELF_HOSTED_RE = re.compile(r"self-hosted", re.IGNORECASE)
# Lines that may say "self-hosted" without selecting a runner.
SELF_HOSTED_HARMLESS_RE = re.compile(r"runner\.environment|^\s*description\s*:", re.IGNORECASE)

TRUSTED_TRIGGERS = frozenset({"push", "schedule", "workflow_dispatch"})
# deploy.yml: workflow_run of "Release (semantic)" on main only; it deploys on
# the self-hosted test/prod runners by design. workflow_call: only from DEPLOY_CALLERS (#1181).
TRUSTED_TRIGGER_EXCEPTIONS = {"deploy.yml": frozenset({"workflow_run", "workflow_call"})}
# Workflows that may call deploy.yml as a reusable workflow, by manual start only.
DEPLOY_CALLERS = frozenset({"deploy-from-public.yml"})
# Workflows that may target the `prod` runner label (deployments only).
PROD_RUNNER_ALLOWED = frozenset({"deploy.yml"}) | DEPLOY_CALLERS
# Workflows that may push container images, from main only.
PACKAGE_PUBLISHERS = frozenset({"publish-images.yml"})
PACKAGES_WRITE_RE = re.compile(r"\bpackages[\"']?\s*:\s*[\"']?write\b|\bpermissions[\"']?\s*:\s*[\"']?write-all\b")
PUSH_MAIN_ONLY_RE = re.compile(r"^on:\n  push:\n    branches: \[main\]\n(?=\S|\Z)", re.MULTILINE)
DEPLOY_CALL_RE = re.compile(r"\buses[\"']?\s*:.*/\.github/workflows/deploy\.ya?ml", re.IGNORECASE)
# Status functions that replace the implicit success() of a job-level `if:` (success() itself does not help).
STATUS_FUNCTION_RE = re.compile(r"\b(?:always|cancelled|failure)\s*\(\s*\)", re.IGNORECASE)
JOB_RE = re.compile(r"""^  ["']?(?P<job>[A-Za-z_][\w-]*)["']?\s*:\s*(?:#.*)?$""")
JOB_KEY_RE = re.compile(r"""^    ["']?(?P<key>[A-Za-z_][\w-]*)["']?\s*:(?P<value>.*)$""")
# The only value a runner variable may have to leave the hosted runners.
AUDIT_RUNNER_VALUE = '["self-hosted","audit"]'
INPUT_RUNNER_GUARD = f"inputs.runner == '{AUDIT_RUNNER_VALUE}' && inputs.runner || '\"ubuntu-latest\"'"


def runner_guard(var: str) -> str:
    """Return the canonical expression body that reads runner variable ``var``.

    It yields :data:`AUDIT_RUNNER_VALUE` only for schedule / workflow_dispatch /
    push on ``main`` or ``dev`` and only when the variable has exactly that
    value. Anything else (a typo, a ``prod``/``test`` label, text that would
    break ``fromJSON``, an unset variable, a pull_request) yields
    ``"ubuntu-latest"``. Wrap it in ``fromJSON(...)`` for ``runs-on`` or pass
    it as the reusable input ``runner``.
    """
    return (
        "(github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'"
        " || github.event_name == 'push')"
        " && (github.ref == 'refs/heads/main' || github.ref == 'refs/heads/dev')"
        f" && vars.{var} == '{AUDIT_RUNNER_VALUE}' && vars.{var} || '\"ubuntu-latest\"'"
    )


def _var_name(match: re.Match[str]) -> str:
    return match.group("dot") or match.group("key")


def _strip_guards(line: str) -> str:
    """Remove every canonical guard from ``line``."""
    for match in list(VAR_READ_RE.finditer(line)):
        line = line.replace(runner_guard(_var_name(match)), "")
    return line.replace(INPUT_RUNNER_GUARD, "")


def triggers(lines: list[str]) -> set[str]:
    """Return the event names under the top-level ``on:`` key (any form)."""
    for index, line in enumerate(lines):
        match = ON_RE.match(line)
        if not match:
            continue
        inline = match.group("inline").split("#", 1)[0].strip()
        if inline:
            return set(re.findall(r"[A-Za-z_][\w-]*", re.sub(r":[^,}]*", "", inline)))
        found: set[str] = set()
        child_indent = None
        for child in lines[index + 1 :]:
            if not child.strip():
                continue
            indent = len(child) - len(child.lstrip())
            if indent == 0:
                break
            child_indent = indent if child_indent is None else child_indent
            key = KEY_RE.match(child)
            if indent == child_indent and key:
                found.add(key.group("key"))
        return found
    return set()


def _values(lines: list[str], key_re: re.Pattern[str]) -> list[tuple[int, str, bool]]:
    """Return ``(line_number, text, group_form)`` for each value of ``key_re``."""
    values = []
    for index, line in enumerate(lines):
        match = key_re.match(line)
        if not match:
            continue
        parts = [match.group("value")]
        indent = len(match.group("indent"))
        group_form = False
        if not parts[0].strip():
            for child in lines[index + 1 :]:
                if not child.strip():
                    continue
                child_indent = len(child) - len(child.lstrip())
                item = LIST_ITEM_RE.match(child)
                if item and child_indent >= indent:
                    parts.append(item.group("value"))
                elif child_indent > indent:
                    group_form = True  # runs-on: {group: ..., labels: ...}
                    parts.append(child.strip())
                else:
                    break
        values.append((index + 1, " ".join(parts), group_form))
    return values


def _dynamic(value: str) -> bool:
    """True when ``value`` has an expression other than ``matrix.*``."""
    return any(not STATIC_EXPR_RE.match(m.group("body")) for m in EXPR_RE.finditer(value))


def check_runners(name: str, text: str) -> list[str]:
    """Return the self-hosted runner problems found in one workflow's text."""
    problems = []
    lines = ["" if line.lstrip().startswith("#") else line for line in text.splitlines()]
    exempt = TRUSTED_TRIGGER_EXCEPTIONS.get(name, frozenset())
    untrusted = triggers(lines) - TRUSTED_TRIGGERS - exempt
    if name in DEPLOY_CALLERS and triggers(lines) != {"workflow_dispatch"}:
        problems.append(f"{name}: deploys to production, so workflow_dispatch must be its only trigger")
    why = f"has untrusted trigger(s) {', '.join(sorted(untrusted))}"
    for number, line in enumerate(lines, start=1):
        stripped = _strip_guards(line)
        for match in VAR_READ_RE.finditer(stripped):
            if "runner" in _var_name(match).lower():
                problems.append(
                    f"{name}:{number}: 'vars.{_var_name(match)}' must be read only through "
                    "the canonical guard (runner_guard in check_workflow_hardening.py)"
                )
        if INPUT_RUNNER_RE.search(stripped):
            problems.append(f"{name}:{number}: 'inputs.runner' must be read only through INPUT_RUNNER_GUARD")
        if untrusted and SELF_HOSTED_RE.search(stripped) and not SELF_HOSTED_HARMLESS_RE.search(line):
            problems.append(f"{name}:{number}: names 'self-hosted' but the workflow {why}")
        if DEPLOY_CALL_RE.search(line) and name not in DEPLOY_CALLERS:
            problems.append(f"{name}:{number}: calls deploy.yml; only {', '.join(sorted(DEPLOY_CALLERS))} may do that")
    runs_on = _values(lines, RUNS_ON_RE)
    # `runner:` with a nested mapping is the input declaration, not a value.
    runner_inputs = [v for v in _values(lines, RUNNER_INPUT_RE) if not v[2]]
    for number, value, group_form in runs_on + runner_inputs:
        value = _strip_guards(value)
        if untrusted and group_form:
            problems.append(f"{name}:{number}: runner-group form, but the workflow {why}")
        elif untrusted and _dynamic(value):
            problems.append(
                f"{name}:{number}: dynamic runner (only matrix.* or the canonical guard), "
                f"but the workflow {why}"
            )
        if PROD_LABEL_RE.search(value) and name not in PROD_RUNNER_ALLOWED:
            problems.append(
                f"{name}:{number}: targets the 'prod' runner; only "
                f"{', '.join(sorted(PROD_RUNNER_ALLOWED))} may deploy there"
            )
    return problems


def check_packages(name: str, text: str) -> list[str]:
    """Return the problems with package (container image) write access."""
    code = "".join(line + "\n" for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#"))
    if name in PACKAGE_PUBLISHERS:
        if PUSH_MAIN_ONLY_RE.search(code):
            return []
        return [f"{name}: publishes images, so a push to main must be its only trigger"]
    if PACKAGES_WRITE_RE.search(code):
        return [f"{name}: may write packages; only {', '.join(sorted(PACKAGE_PUBLISHERS))} may publish"]
    return []


def _jobs(text: str) -> dict[str, dict[str, str]]:
    """Return ``{job id: {"needs": text, "if": text}}`` (two-space indentation, as prettier writes it)."""
    jobs: dict[str, dict[str, str]] = {}
    in_jobs = False
    job = key = ""
    for raw in text.splitlines():
        line = re.sub(r"(^|\s)#.*$", "", raw).rstrip()
        if not line:
            continue
        if not line.startswith(" "):
            in_jobs = line.startswith("jobs:")
            continue
        if not in_jobs:
            continue
        if match := JOB_RE.match(line):
            job, key = match.group("job"), ""
            jobs[job] = {"needs": "", "if": ""}
        elif job and (match := JOB_KEY_RE.match(line)):
            key = match.group("key")
            if key in jobs[job]:
                jobs[job][key] = match.group("value")
        elif job and key in jobs[job]:
            jobs[job][key] += " " + line.strip()
    return jobs


def check_needs_chain(name: str, text: str) -> list[str]:
    """Return the jobs that GitHub skips although the job they wait for ran (#172).

    Without a status function, a job's ``if:`` gets an implicit ``success()``, which looks at every
    ancestor in the ``needs`` chain. A job with ``always()`` runs after a skipped job, but the jobs
    that need it are still skipped, whatever their own condition says.
    """
    jobs = _jobs(text)
    needs = {job: set(re.findall(r"[A-Za-z_][\w-]*", keys["needs"])) & jobs.keys() for job, keys in jobs.items()}
    tolerant = {job for job, keys in jobs.items() if STATUS_FUNCTION_RE.search(keys["if"])}
    problems = []
    for job in jobs.keys() - tolerant:
        ancestors: set[str] = set()
        todo = set(needs[job])
        while todo:
            current = todo.pop()
            ancestors.add(current)
            todo |= needs[current] - ancestors
        if found := sorted(ancestors & tolerant):
            problems.append(
                f"{name}: job '{job}' needs '{', '.join(found)}', which runs despite skipped jobs, but is itself "
                "skipped by the implicit success(); add !cancelled() and check needs.<job>.result in its 'if:'"
            )
    return sorted(problems)


def check_pins(name: str, text: str) -> list[str]:
    """Return the ``uses:`` references in ``text`` that are not pinned."""
    problems = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = USES_RE.match(line)
        if not match:
            continue
        ref = match.group("ref").strip("'\"")
        if ref.startswith("./") or DOCKER_DIGEST_RE.match(ref) or SHA_RE.search(ref):
            continue
        problems.append(f"{name}:{number}: '{ref}' is not pinned to a 40-hex commit SHA")
    return problems


def check_text(name: str, text: str) -> list[str]:
    """Return the problems found in one workflow file's text."""
    problems = check_pins(name, text)
    if not any(TOP_PERMISSIONS_RE.match(line) for line in text.splitlines()):
        problems.append(f"{name}: missing top-level 'permissions:' block")
    problems.extend(check_runners(name, text))
    problems.extend(check_packages(name, text))
    problems.extend(check_needs_chain(name, text))
    return problems


def check_dir(workflow_dir: Path) -> list[str]:
    """Check all workflow files in ``workflow_dir``."""
    files = sorted([*workflow_dir.glob("*.yml"), *workflow_dir.glob("*.yaml")])
    if not files:
        return [f"{workflow_dir}: no workflow files found"]
    problems: list[str] = []
    for path in files:
        problems.extend(check_text(path.name, path.read_text(encoding="utf-8")))
    actions_dir = workflow_dir.parent / "actions"
    for path in sorted([*actions_dir.rglob("action.yml"), *actions_dir.rglob("action.yaml")]):
        name = path.relative_to(workflow_dir.parent).as_posix()
        problems.extend(check_pins(name, path.read_text(encoding="utf-8")))
    return problems


def main(argv: list[str]) -> int:
    """CLI entry point; exit code 1 when any problem is found."""
    workflow_dir = Path(argv[1]) if len(argv) > 1 else Path(".github/workflows")
    problems = check_dir(workflow_dir)
    for problem in problems:
        print(f"::error::{problem}")
    if problems:
        return 1
    print(
        "All workflows pinned by SHA, declare top-level permissions, keep "
        "untrusted triggers off self-hosted runners and audits off prod, and "
        "have no job that an earlier skipped job silently skips."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
