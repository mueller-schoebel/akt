"""Rule vocabulary of the PII inventory and its parser.

Rules are written in code exactly as in the inventory tables
(``DUMMY_NAME(len)``, ``PSEUDO(K,email)``, ...) so a test can compare both.
"""

import re
from dataclasses import dataclass
from enum import StrEnum

from app.core.shared.exceptions import ValidationError

CATEGORIES = frozenset(
    {"DIRECT", "QUASI", "FREETEXT", "CRED", "BEHAV", "TECH", "BIZ", "ORG"}
)

# table -> column -> (category, rule text)
TableRules = dict[str, dict[str, tuple[str, str]]]


class RuleKind(StrEnum):
    """Rule names of the fixed inventory vocabulary."""

    KEEP = "KEEP"
    DUMMY_NAME = "DUMMY_NAME"
    DUMMY_ORG_NAME = "DUMMY_ORG_NAME"
    DUMMY_PHONE = "DUMMY_PHONE"
    DUMMY_STREET = "DUMMY_STREET"
    DUMMY_HOUSENO = "DUMMY_HOUSENO"
    DUMMY_CITY = "DUMMY_CITY"
    DUMMY_URL = "DUMMY_URL"
    DUMMY_TEXT = "DUMMY_TEXT"
    PSEUDO = "PSEUDO"
    GENERALIZE = "GENERALIZE"
    JSON_MAP = "JSON_MAP"
    REGEN_SECRET = "REGEN_SECRET"  # noqa: S105  # nosec B105 - rule name, not a secret
    UNUSABLE_HASH = "UNUSABLE_HASH"
    KEEP_PATH = "KEEP_PATH"
    DELETE_ROWS = "DELETE_ROWS"


@dataclass(frozen=True)
class Rule:
    """A parsed rule: its kind plus the raw argument text (may be empty)."""

    kind: RuleKind
    arg: str = ""

    @property
    def last_arg(self) -> str:
        """Last comma-separated argument (e.g. ``email`` of ``PSEUDO(K,email)``)."""
        return self.arg.split(",")[-1].strip()


@dataclass(frozen=True)
class ColumnRule:
    """Category plus parsed rule of one column."""

    category: str
    rule: Rule
    text: str


_PATTERN = re.compile(r"^([A-Z_]+)(?:\((.*)\))?$")


def parse_rule(text: str) -> Rule:
    """Parse an inventory rule string such as ``PSEUDO(K,email)``.

    Args:
        text: Rule text as written in the inventory.

    Returns:
        The parsed Rule.

    Raises:
        ValidationError: If the text is not part of the fixed vocabulary.
    """
    match = _PATTERN.match(text.strip())
    if match is None or match.group(1) not in RuleKind.__members__:
        raise ValidationError(
            f"Unknown anonymization rule: {text!r}",
            error_code="anonymize.rule_unknown",
        )
    return Rule(RuleKind(match.group(1)), match.group(2) or "")


def build_column_rule(category: str, text: str) -> ColumnRule:
    """Validate category and parse rule text into a ColumnRule."""
    if category not in CATEGORIES:
        raise ValidationError(
            f"Unknown PII category: {category!r}",
            error_code="anonymize.category_unknown",
        )
    return ColumnRule(category, parse_rule(text), text)
