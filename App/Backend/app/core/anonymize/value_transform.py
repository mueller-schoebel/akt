"""Replace single column values according to their rule (no database access)."""

import re
from typing import Any

from app.core.anonymize import config, dummy_data
from app.core.anonymize.pseudonyms import Pseudonymizer
from app.core.anonymize.rule_spec import Rule, RuleKind, parse_rule
from app.core.shared.exceptions import ValidationError

# JSON_MAP: rule per JSON key; keys not listed here are removed (inventory).
JSON_KEY_RULES = {
    "first_name": "DUMMY_NAME(len)",
    "last_name": "DUMMY_NAME(len)",
    "street": "DUMMY_STREET(len)",
    "city": "DUMMY_CITY",
    "postal_code": f"GENERALIZE(plz,{config.PLZ_KEEP_DIGITS})",
    "requested_at": "KEEP",
    "delivery_method": "KEEP",
}
_TRAILING_NUMBER = re.compile(r"(\d+)\D*$")


class ValueTransformer:
    """Applies rules to values; holds per-run state for unique pseudonyms."""

    def __init__(self, pseudo: Pseudonymizer) -> None:
        """Create a transformer around the run's pseudonymizer.

        Args:
            pseudo: Keyed derivation helper (holds K).
        """
        self._p = pseudo
        self._seen: dict[tuple[str, str], dict[str, str]] = {}
        self._issued: dict[tuple[str, str], dict[str, str]] = {}

    def transform(self, rule: Rule, value: Any, table: str, column: str) -> Any:
        """Return the replacement for ``value`` (NULL and empty stay as they are).

        Args:
            rule: Parsed rule of the column.
            value: Original value.
            table: Table name (selects e-mail prefix and uniqueness handling).
            column: Column name (selects the first/last-name pool).

        Returns:
            The replacement value.

        Raises:
            ValidationError: For rules that act on rows, not values.
        """
        kind = rule.kind
        if kind in (RuleKind.KEEP, RuleKind.KEEP_PATH):
            return value
        if kind is RuleKind.UNUSABLE_HASH:
            return config.UNUSABLE_PASSWORD_HASH
        if value is None or value == "":
            return value
        if kind is RuleKind.JSON_MAP:
            return self._json(value, table, column)
        handler = getattr(self, f"_{kind.value.lower()}", None)
        if handler is None:
            raise ValidationError(
                f"Rule {kind.value} is applied per row/table, not per value",
                error_code="anonymize.rule_not_value_level",
            )
        return handler(rule, str(value), table, column)

    def _json(self, value: Any, table: str, column: str) -> dict:
        if not isinstance(value, dict):
            return {}
        out = {}
        for key, item in value.items():
            if key in JSON_KEY_RULES:
                rule = parse_rule(JSON_KEY_RULES[key])
                out[key] = self.transform(rule, item, table, key)
        return out

    def _dummy_name(self, rule: Rule, value: str, table: str, column: str) -> str:
        pool = (
            dummy_data.LAST_NAMES if column == "last_name" else dummy_data.FIRST_NAMES
        )
        return self._p.pick(f"name:{column}", value, pool)

    def _dummy_org_name(self, rule: Rule, value: str, table: str, column: str) -> str:
        return self._p.pick("org", value, dummy_data.ORG_NAMES)

    def _dummy_city(self, rule: Rule, value: str, table: str, column: str) -> str:
        return self._p.pick("city", value, dummy_data.CITIES, by_length=False)

    def _dummy_url(self, rule: Rule, value: str, table: str, column: str) -> str:
        return f"https://example.invalid/d-{self._p.hex('url', value, 8)}"

    def _dummy_phone(self, rule: Rule, value: str, table: str, column: str) -> str:
        digits = dummy_data.PHONE_PREFIX + self._p.digits("phone", value, len(value))
        return digits[: len(value)]

    def _dummy_houseno(self, rule: Rule, value: str, table: str, column: str) -> str:
        return self._number("houseno", value, len(value))

    def _dummy_street(self, rule: Rule, value: str, table: str, column: str) -> str:
        name = self._p.pick("street", value, dummy_data.STREET_NAMES, by_length=False)
        match = _TRAILING_NUMBER.search(value)
        if match is None:
            return name
        return f"{name} {self._number('streetno', value, len(match.group(1)))}"

    def _number(self, domain: str, value: str, count: int) -> str:
        digits = self._p.digits(domain, value, count)
        if digits[0] == "0":
            digits = "1" + digits[1:]
        return digits if digits != value else "9" + digits[1:]

    def _dummy_text(self, rule: Rule, value: str, table: str, column: str) -> str:
        fitting = [c for c in config.TEXT_LENGTH_CLASSES if c <= len(value)]
        target = max(fitting) if fitting else len(value)
        text = dummy_data.PLACEHOLDER_TEXT * (target // 10 + 1)
        return text[:target]

    def _generalize(self, rule: Rule, value: str, table: str, column: str) -> str:
        keep = config.PLZ_KEEP_DIGITS
        rest = self._p.digits("plz", value, max(len(value) - keep, 0))
        out = value[:keep] + rest
        return out if out != value else out[:-1] + str((int(out[-1]) + 1) % 10)

    def _pseudo(self, rule: Rule, value: str, table: str, column: str) -> str:
        fmt = rule.last_arg
        normalized = value.strip().lower()
        if fmt == "email":
            prefix = "p"
            if config.PSEUDO_EMAIL_PREFIX_PER_TABLE:
                prefix = config.EMAIL_PREFIX_BY_TABLE.get(table, "x")
            hexpart = self._p.hex("email", normalized, 12)
            out = f"{prefix}-{hexpart}@example.invalid"
        elif fmt == "username":
            out = f"user-{self._p.hex('username', normalized, 8)}"
        else:
            raise ValidationError(
                f"Unknown PSEUDO format {fmt!r}", error_code="anonymize.rule_unknown"
            )
        if (table, column) in config.UNIQUE_PSEUDO_COLUMNS:
            out = self._unique(table, column, value, out)
        return out

    def _unique(self, table: str, column: str, raw: str, out: str) -> str:
        by_raw = self._seen.setdefault((table, column), {})
        owner = self._issued.setdefault((table, column), {})
        if raw in by_raw:
            return by_raw[raw]
        candidate, n = out, 1
        while owner.get(candidate, raw) != raw:
            n += 1
            local, _, domain = out.partition("@")
            candidate = f"{local}-{n}" + (f"@{domain}" if domain else "")
        by_raw[raw] = candidate
        owner[candidate] = raw
        return candidate
