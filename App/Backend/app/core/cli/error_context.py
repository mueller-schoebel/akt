"""Describe an error for CLI output.

Domain exception messages are static (see ``.agents/AGENTS.md`` section 5), so
the command that knows the arguments adds them to what the operator sees.
"""


def _constraint_name(error: BaseException) -> str | None:
    """Return the violated constraint of a database error or of its cause, if known."""
    for candidate in (error, error.__cause__):
        diag = getattr(getattr(candidate, "orig", None), "diag", None)
        name = getattr(diag, "constraint_name", None)
        if name:
            return str(name)
    return None


def describe_error(error: Exception, **context: object) -> str:
    """Return the error message followed by the details an operator needs.

    Args:
        error: The caught exception.
        **context: Command arguments to name, e.g. ``year=2026``. Never pass secrets.

    Returns:
        ``"<message> (<key>: <value>, ..., error_code: ..., constraint: ...)"``;
        unknown details are left out.
    """
    details = {
        **context,
        "error_code": getattr(error, "error_code", None),
        "constraint": _constraint_name(error),
    }
    known = ", ".join(f"{key}: {value}" for key, value in details.items() if value is not None)
    return f"{error} ({known})" if known else str(error)
