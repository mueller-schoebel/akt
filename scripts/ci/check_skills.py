"""Check agent skills structurally (issue #43).

Stdlib only. Every skill in ``.agents/skills`` (the source), every ``SKILL.md`` below
``.github/agents/skills`` and the Claude-only skills in ``.claude/skills`` must have

* ``skill-file``: a ``SKILL.md`` in its directory,
* ``frontmatter``: a ``---`` block at the top,
* ``name``: equal to the directory name,
* ``description``: starting with ``Use when`` (the trigger),
* ``path:<p>``: no reference to a missing file. Checked are Markdown links and inline code
  spans that start with one of ``ROOT_PREFIXES``; fenced blocks and placeholders are not,
  and neither is shorthand such as ``app/...`` or ``src/...``,
* ``check``: a ``## Check`` section that runs at least one existing make target.

The other ``.claude/skills`` are copies and covered by ``scripts/sync_skills.py --check``.

``BASELINE`` lists the findings of skills that are not finished yet, one entry per finding.
A new finding fails, and so does a stale entry: the list only shrinks. Its size is the
``skill_findings`` ratchet in ``.ratchets/baseline.json``.

Usage: ``python3 scripts/ci/check_skills.py [repo_root]``
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from check_make_target_drift import MAKE_RE, check_calls, doc_lines, load_makefiles, parse_make_args  # noqa: E402
from sync_skills import CLAUDE_ONLY  # noqa: E402

ROOT_PREFIXES = ("App/", "Docs/", "scripts/", ".agents/", ".claude/", ".github/", ".husky/", ".ratchets/", ".semgrep/")
PLACEHOLDER_RE = re.compile(r"[<>*?{}\[\]$…]|\.\.\.")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
SPAN_RE = re.compile(r"`([^`\n]+)`")
LINK_RE = re.compile(r"\]\(([^)\s]+)[^)]*\)")
DESCRIPTION_START = "Use when"

BASELINE: set[str] = {
    ".agents/skills/add-backend-endpoint check",
    ".agents/skills/add-backend-endpoint description",
    ".agents/skills/add-backend-endpoint path:App/Backend/app/routes",
    ".agents/skills/add-backend-endpoint path:App/Backend/app/services",
    ".agents/skills/add-backend-endpoint path:App/Backend/tests",
    ".agents/skills/add-frontend-feature check",
    ".agents/skills/add-frontend-feature description",
    ".agents/skills/api-url-prefix-validation check",
    ".agents/skills/api-url-prefix-validation description",
    ".agents/skills/backend-docstring-guide check",
    ".agents/skills/backend-docstring-guide description",
    ".agents/skills/cryptographic-randomness-for-security check",
    ".agents/skills/cryptographic-randomness-for-security description",
    ".agents/skills/datetime-timezone-best-practices check",
    ".agents/skills/datetime-timezone-best-practices description",
    ".agents/skills/design-system-extraction check",
    ".agents/skills/design-system-extraction description",
    ".agents/skills/extract-atomic-components check",
    ".agents/skills/extract-atomic-components description",
    ".agents/skills/extract-variables check",
    ".agents/skills/extract-variables description",
    ".agents/skills/frontend-docstring-guide check",
    ".agents/skills/frontend-docstring-guide description",
    ".agents/skills/frontend-jsdoc-completion-guide check",
    ".agents/skills/frontend-jsdoc-completion-guide description",
    ".agents/skills/i18n-ally-translation-management check",
    ".agents/skills/i18n-ally-translation-management description",
    ".agents/skills/i18n-ally-translation-management path:../Testing/i18n-testing.md",
    ".agents/skills/i18n-ally-translation-management path:./backend-i18n-extraction.md",
    ".agents/skills/i18n-ally-translation-management path:./frontend-code-quality.md",
    ".agents/skills/i18n-ally-translation-management path:./i18n-testing.md",
    ".agents/skills/identify-relevant-docs check",
    ".agents/skills/identify-relevant-docs description",
    ".agents/skills/msw-testing check",
    ".agents/skills/msw-testing description",
    ".agents/skills/po-orchestrator check",
    ".agents/skills/po-orchestrator description",
    ".agents/skills/pre-commit-quality_check check",
    ".agents/skills/pre-commit-quality_check description",
    ".agents/skills/recap-and-extract-learnings check",
    ".agents/skills/recap-and-extract-learnings description",
    ".agents/skills/requirements-based-testing check",
    ".agents/skills/requirements-based-testing description",
    ".agents/skills/testing-dumb-components check",
    ".agents/skills/testing-dumb-components description",
    ".agents/skills/testing-non-deterministic-code check",
    ".agents/skills/testing-non-deterministic-code description",
    ".agents/skills/testing-non-deterministic-code path:../documentation/ops/security/security-practices.md",
    ".agents/skills/ticket-test-protocol check",
    ".agents/skills/ticket-test-protocol description",
    ".agents/skills/typescript-type-safety-tests check",
    ".agents/skills/typescript-type-safety-tests description",
    ".claude/skills/compliance-review check",
    ".claude/skills/compliance-review description",
    ".claude/skills/review-failure-analysis check",
    ".claude/skills/review-failure-analysis description",
}


def frontmatter(text: str) -> dict[str, str] | None:
    """Return the top-level ``key: value`` pairs of the leading ``---`` block, or None."""
    match = re.match(r"---\n(.*?)\n---\s*\n", text, re.S)
    if not match:
        return None
    values: dict[str, str] = {}
    key = ""
    for line in match.group(1).splitlines():
        entry = re.match(r"([\w-]+):\s*(.*)$", line)
        if entry:
            key, value = entry.group(1), entry.group(2).strip()
            values[key] = "" if value[:1] in (">", "|") else value.strip("\"'")
        elif key and line.startswith((" ", "\t")):
            values[key] = f"{values[key]} {line.strip()}".strip()
    return values


def unfenced(text: str) -> str:
    """Return ``text`` with the content of fenced code blocks blanked, line numbers kept."""
    out, fence = [], ""
    for line in text.splitlines():
        marker = FENCE_RE.match(line)
        if marker and not fence:
            fence = marker.group(1)
        elif marker and marker.group(1) == fence:
            fence = ""
        elif not fence:
            out.append(line)
            continue
        out.append("")
    return "\n".join(out)


def missing_paths(root: Path, skill_dir: Path, text: str) -> set[str]:
    """Return every referenced file or directory that does not exist."""
    prose = unfenced(text)
    missing = set()
    for span in SPAN_RE.findall(prose):
        path = re.sub(r"(#.*|(:\d+)+(-\d+)?)$", "", span).removeprefix("/")
        if path.startswith(ROOT_PREFIXES) and " " not in path and not PLACEHOLDER_RE.search(path):
            if not (root / path).exists():
                missing.add(path)
    for link in LINK_RE.findall(SPAN_RE.sub("", prose)):
        path = link.split("#", 1)[0]
        if not path or re.match(r"[a-z][a-z0-9+.-]*:", path) or PLACEHOLDER_RE.search(path):
            continue
        base = root / path.lstrip("/") if path.startswith("/") else skill_dir / path
        if not base.exists():
            missing.add(path)
    return missing


def has_check(text: str, makefiles: dict) -> bool:
    """Return whether the ``## Check`` section runs at least one existing make target."""
    lines, prose = text.splitlines(), unfenced(text).splitlines()
    start = next((i for i, line in enumerate(prose) if re.match(r"##\s+Check\s*$", line)), None)
    if start is None:
        return False
    end = next((i for i in range(start + 1, len(prose)) if re.match(r"##?\s", prose[i])), len(prose))
    for call in doc_lines("\n".join(lines[start + 1 : end])):
        targets = [t for m in MAKE_RE.finditer(call[1]) for t in parse_make_args(m.group("args"))[1]]
        if targets and not check_calls("skill", [call], makefiles):
            return True
    return False


def skill_findings(root: Path, skill_dir: Path, makefiles: dict) -> set[str]:
    """Return the finding codes of one skill directory."""
    file = skill_dir / "SKILL.md"
    if not file.is_file():
        return {"skill-file"}
    text = file.read_text(encoding="utf-8")
    codes = {f"path:{path}" for path in missing_paths(root, skill_dir, text)}
    meta = frontmatter(text)
    if meta is None:
        codes.add("frontmatter")
    else:
        if meta.get("name") != skill_dir.name:
            codes.add("name")
        if not meta.get("description", "").startswith(DESCRIPTION_START):
            codes.add("description")
    if not has_check(text, makefiles):
        codes.add("check")
    return codes


def skill_dirs(root: Path) -> list[Path]:
    """Return every skill directory that is checked."""
    source = root / ".agents" / "skills"
    dirs = {p for p in source.glob("*") if p.is_dir()}
    dirs |= {p.parent for p in (root / ".github" / "agents" / "skills").rglob("SKILL.md")}
    dirs |= {p for name in CLAUDE_ONLY if (p := root / ".claude" / "skills" / name).is_dir()}
    return sorted(dirs)


def findings(root: Path) -> set[str]:
    """Return all findings as ``<skill directory> <code>``."""
    makefiles = load_makefiles(root)
    return {
        f"{skill.relative_to(root).as_posix()} {code}"
        for skill in skill_dirs(root)
        for code in skill_findings(root, skill, makefiles)
    }


def problems(root: Path, baseline: set[str]) -> list[str]:
    """Return new findings and stale baseline entries."""
    found = findings(root)
    if not skill_dirs(root):
        return [f"{root}: no skills found"]
    return [f"new: {f}" for f in sorted(found - baseline)] + [f"stale: {f}" for f in sorted(baseline - found)]


def main(argv: list[str]) -> int:
    """CLI entry point; exit code 1 on a new finding or a stale baseline entry."""
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parents[2]
    found = problems(root, BASELINE)
    for problem in found:
        print(f"::error::{problem}")
    if found:
        print("Fix new findings in .agents/skills; remove stale entries from BASELINE and lower skill_findings.")
        return 1
    print(f"agent skills ok ({len(BASELINE)} known findings in the baseline).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
