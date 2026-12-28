#!/usr/bin/env python3
"""Check that every domain-exception raise passes an explicit error_code.

AGENTS.md §5 requires every domain exception (ValidationError, NotFoundError,
AlreadyExistsError, AuthenticationError, PermissionError, DatabaseError,
InvalidTypeError — see app/core/shared/exceptions.py) to be raised with an
explicit `error_code` kwarg. `error_code` is an *optional* constructor
argument with a generic per-type default, though, so a `raise` that forgets
it is syntactically valid and silently falls back to that generic code
instead of a specific, translatable one — nothing else catches this.
check_error_code_translations.py doesn't either: it only checks codes that
*are* present against the frontend's translations, so a raise that omits
error_code entirely is invisible to it.

This is a static, name-based check (matching on the exception class's bare
name via AST, not resolving imports): a `raise ValidationError(...)` is
flagged regardless of how `ValidationError` got into scope (direct import,
aliased import, `module.ValidationError` attribute access), which also
means an unrelated class that happens to share one of these names would be
flagged too. That tradeoff is deliberate — these are exactly the names the
convention was written for, imported from exactly one place
(app/core/shared/exceptions.py) everywhere in this codebase, and it keeps
the check simple and dependency-free (stdlib `ast` only) rather than
needing full import resolution to do string matching correctly across
multi-line raise calls, which is precisely where a regex-based version of
this check would silently miss real violations (verified empirically:
most raises in this codebase span multiple lines, with error_code on its
own line — an AST call's keyword list is line-position-agnostic).

Usage: python3 scripts/check_error_code_required.py
"""

import ast
import sys
from pathlib import Path

BACKEND_APP_DIR = Path(__file__).parent.parent / "app"

DOMAIN_EXCEPTION_NAMES = {
    "ValidationError",
    "InvalidTypeError",
    "NotFoundError",
    "AlreadyExistsError",
    "DatabaseError",
    "PermissionError",
    "AuthenticationError",
}


def _exception_class_name(func: ast.expr) -> str | None:
    """Return the bare class name a `raise X(...)` call's callee resolves to.

    Args:
        func: The `.func` node of the `ast.Call` being raised — either a
            plain name (`ValidationError(...)`) or an attribute access
            (`exceptions.ValidationError(...)`).

    Returns:
        The bare class name, or None if `func` is some other expression
        (e.g. a call result) this check doesn't need to handle.
    """
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _has_error_code_kwarg(call: ast.Call) -> bool:
    """Check whether a call passes error_code explicitly (by name or **spread).

    Args:
        call: The `ast.Call` node to inspect.

    Returns:
        True if `error_code=...` is passed by name, or if the call spreads
        an unknown `**mapping` (can't statically rule out error_code being
        in it, so treated as compliant to avoid a false positive).
    """
    return any(kw.arg == "error_code" or kw.arg is None for kw in call.keywords)


def check_file(path: Path) -> list[tuple[int, str]]:
    """Find every domain-exception raise in one file missing error_code.

    Args:
        path: The Python source file to check.

    Returns:
        A list of (line number, exception class name) for each violation.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    violations = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call):
            continue
        name = _exception_class_name(node.exc.func)
        if name in DOMAIN_EXCEPTION_NAMES and not _has_error_code_kwarg(node.exc):
            violations.append((node.lineno, name))
    return violations


def _is_test_file(path: Path) -> bool:
    """Check whether a path is a test/fixture module exempt from this check.

    Args:
        path: The Python source file to check.

    Returns:
        True for co-located `<name>_test.py` files and conftest.py — this
        codebase's test-file naming convention (see AGENTS.md §6).
    """
    return path.name == "conftest.py" or path.name.endswith("_test.py")


def main() -> int:
    """Scan the backend app/ tree and report any missing-error_code raises.

    Returns:
        0 if every domain-exception raise passes error_code explicitly,
        1 otherwise (with each violation printed).
    """
    findings = []
    for path in sorted(BACKEND_APP_DIR.rglob("*.py")):
        if _is_test_file(path):
            continue
        for lineno, name in check_file(path):
            rel = path.relative_to(BACKEND_APP_DIR.parent)
            findings.append(f"{rel}:{lineno}: raise {name}(...) without an explicit error_code")

    if not findings:
        print("✅ Every domain exception raise passes an explicit error_code.")
        return 0

    print(f"\n❌ {len(findings)} raise(s) of a domain exception without an explicit error_code:")
    for finding in findings:
        print(f"  {finding}")
    print('\nSee AGENTS.md §5 — pass error_code="<domain>.<reason>" explicitly.')
    return 1


if __name__ == "__main__":
    sys.exit(main())
