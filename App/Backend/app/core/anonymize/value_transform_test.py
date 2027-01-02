"""Unit tests for pseudonym derivation and per-rule value replacement."""

import pytest

from app.core.anonymize.pseudonyms import Pseudonymizer
from app.core.anonymize.rule_spec import parse_rule
from app.core.anonymize.value_transform import ValueTransformer

KEY = b"unit-test-key-0123456789"


def make(key: bytes = KEY) -> ValueTransformer:
    return ValueTransformer(Pseudonymizer(key))


def run(rule: str, value, table="customer", column="first_name", t=None):
    return (t or make()).transform(parse_rule(rule), value, table, column)


@pytest.mark.parametrize("value", [None, ""])
@pytest.mark.parametrize(
    "rule",
    [
        "DUMMY_NAME(len)",
        "DUMMY_PHONE(len)",
        "PSEUDO(K,email)",
        "DUMMY_TEXT(len)",
        "DUMMY_URL",
    ],
)
def test_null_and_empty_stay(rule, value):
    assert run(rule, value) == value


def test_pseudonym_is_deterministic_and_key_dependent():
    a = run("PSEUDO(K,email)", "Max@Example.com", "customer", "email")
    assert a == run("PSEUDO(K,email)", "max@example.com ", "customer", "email")
    assert a != run(
        "PSEUDO(K,email)",
        "max@example.com",
        "customer",
        "email",
        make(b"another-key-0123456789"),
    )
    assert a.startswith("c-") and a.endswith("@example.invalid")


def test_email_hex_is_shared_between_tables():
    acc = run("PSEUDO(K,email)", "x@y.example.com", "customer_account", "email")
    cust = run("PSEUDO(K,email)", "x@y.example.com", "customer", "email")
    assert acc.split("-")[1] == cust.split("-")[1]


def test_unique_columns_get_suffix_on_collision():
    t = make()
    first = t.transform(
        parse_rule("PSEUDO(K,email)"), "A@x.example.com", "customer_account", "email"
    )
    second = t.transform(
        parse_rule("PSEUDO(K,email)"), "a@x.example.com", "customer_account", "email"
    )
    assert first != second
    assert (
        t.transform(
            parse_rule("PSEUDO(K,email)"),
            "A@x.example.com",
            "customer_account",
            "email",
        )
        == first
    )


def test_username_format():
    assert run("PSEUDO(K,username)", "alice", "user", "username").startswith("user-")


def test_dummy_name_never_equals_original_and_keeps_length_class():
    out = run("DUMMY_NAME(len)", "Anna")
    assert out != "Anna" and abs(len(out) - 4) <= 1
    assert "LEAK" not in run("DUMMY_NAME(len)", "E2E-LEAK-Name")


def test_phone_keeps_length_and_is_fictional():
    out = run("DUMMY_PHONE(len)", "+49 171 1234567", "donators", "phone")
    assert len(out) == len("+49 171 1234567") and "1234567" not in out


def test_street_keeps_digit_run_length():
    out = run("DUMMY_STREET(len)", "Hauptstr. 123", "customer", "street")
    assert out.split()[-1].isdigit() and len(out.split()[-1]) == 3


def test_generalize_plz_keeps_prefix_only():
    out = run("GENERALIZE(plz,2)", "80331", "customer", "postal_code")
    assert out[:2] == "80" and out != "80331" and len(out) == 5


def test_text_placeholder_keeps_length_class():
    out = run("DUMMY_TEXT(len)", "Q" * 130, "items", "notes")
    assert "Q" not in out and 20 < len(out) <= 130


def test_json_map_replaces_known_and_drops_unknown_keys():
    out = run(
        "JSON_MAP",
        {"street": "E2E-LEAK-St 1", "requested_at": "2026-01-01", "evil": "E2E-LEAK"},
        "draw_assignments",
        "address_snapshot",
    )
    assert "evil" not in out and out["requested_at"] == "2026-01-01"
    assert "LEAK" not in str(out)


def test_unusable_hash_and_delete_rows_marker():
    assert run("UNUSABLE_HASH", "$pbkdf2$abc", "user", "password_hash") != "$pbkdf2$abc"


def test_pseudonymizer_never_exposes_key():
    p = Pseudonymizer(KEY)
    assert "unit-test-key" not in repr(p)
    assert not hasattr(p, "__dict__")
