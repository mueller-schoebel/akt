"""Fixture data with recognizable ``E2E-LEAK`` values in every PII-bearing column.

Used by the safeguard tests: after a run, none of these values may remain
anywhere in the database (also not inside JSON columns).
"""

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import Engine

LEAK = "E2E-LEAK"
TS = datetime(2026, 3, 4, 5, 6, 7)


def leak(label: str) -> str:
    """Return a recognizable value tagged with ``label``."""
    return f"{LEAK}-{label}"


def seed_leak_data(engine: Engine, org_schema: str, org_id: str) -> None:
    """Insert one row per PII-bearing table, every PII column filled with LEAK values."""
    stmts = [
        (
            'INSERT INTO public."user" (id, username, email, password_hash, is_active, role, '
            "created_at, last_login, organization_id) VALUES (1001, :u, :e, :h, true, 'admin', :t, :t, :o)",
            {"u": leak("user"), "e": leak("u@x.example.com"), "h": leak("hash")},
        ),
        (
            "INSERT INTO public.user_permissions (user_id, feature, created_at) VALUES (1001, 'draw', :t)",
            {},
        ),
        (
            "INSERT INTO public.super_admin (username, email, password_hash, created_at) "
            "VALUES (:u, :e, :h, :t)",
            {"u": leak("sa"), "e": leak("sa@x.example.com"), "h": leak("sah")},
        ),
        (
            "INSERT INTO public.customer_account (id, email, first_name, last_name, password_hash, "
            "created_at, updated_at) VALUES ('aaaaaaaa-0000-0000-0000-000000000001', :e, :f, :l, :h, :t, :t)",
            {
                "e": leak("acc@x.example.com"),
                "f": leak("af"),
                "l": leak("al"),
                "h": leak("acch"),
            },
        ),
        (
            "INSERT INTO public.customer_account_org_link (customer_account_id, organization_id, "
            "first_claimed_at) VALUES ('aaaaaaaa-0000-0000-0000-000000000001', :o, :t)",
            {},
        ),
        (
            "INSERT INTO public.push_subscription (id, customer_account_id, endpoint, p256dh, auth, "
            "user_agent, created_at) VALUES ('bbbbbbbb-0000-0000-0000-000000000001', "
            "'aaaaaaaa-0000-0000-0000-000000000001', :ep, :p, :a, :ua, :t)",
            {
                "ep": leak("https://push"),
                "p": leak("p256"),
                "a": leak("auth"),
                "ua": leak("ua"),
            },
        ),
        (
            "INSERT INTO public.token_blacklist (jti, token_type, revoked_at, expires_at) "
            "VALUES (:j, 'access', :t, :t)",
            {"j": leak("jti")},
        ),
        (
            "INSERT INTO public.usage_events (event_type, org_id, created_at, year) VALUES ('draw', :o, :t, 2026)",
            {},
        ),
        (
            "INSERT INTO ORG.donators (id, name, email, phone, street, house_number, "
            "postal_code, city, website_url, logo_path, notes) VALUES (1, :n, :e, :p, :s, :hn, :pc, :c, :w, :lp, :no)",
            {
                "n": leak("donor"),
                "e": leak("d@x.example.com"),
                "p": leak("12345"),
                "s": leak("dstreet 12"),
                "hn": leak("12a"),
                "pc": "E2E-LEAK-2",
                "c": leak("dcity"),
                "w": leak("http://w"),
                "lp": "logos/1.png",
                "no": leak("donor note"),
            },
        ),
        (
            "INSERT INTO ORG.items (id, donator_id, name, notes, quantity, unit_price, "
            "raffle_start_day, raffle_end_day, year, created_at, updated_at) "
            "VALUES (1, 1, 'Fahrrad', :no, 1, 10.00, 1, 24, 2026, :t, :t)",
            {"no": leak("item note")},
        ),
        (
            "INSERT INTO ORG.blocks (id, name, notes, start_day, end_day, created_at, updated_at) "
            "VALUES (1, 'Block A', :no, 1, 12, :t, :t)",
            {"no": leak("block note")},
        ),
        (
            "INSERT INTO ORG.draw_result (id, year, draw_at, total_items, total_assigned, "
            "created_at, updated_at) VALUES (1, 2026, :t, 1, 1, :t, :t)",
            {},
        ),
        (
            "INSERT INTO ORG.customer (id, first_name, last_name, email, phone, street, "
            "postal_code, city, notes, portal_account_id, pending_contact_change, created_at, updated_at) "
            "VALUES (1, :f, :l, :e, :p, :s, :pc, :c, :no, 'aaaaaaaa-0000-0000-0000-000000000001', "
            "CAST(:pcc AS json), :t, :t)",
            {
                "f": leak("cf"),
                "l": leak("cl"),
                "e": leak("c@x.example.com"),
                "p": leak("555"),
                "s": leak("cstr 7"),
                "pc": "E2E-LEAK-3",
                "c": leak("ccity"),
                "no": leak("cust note"),
                "pcc": '{"first_name": "E2E-LEAK-pf", "street": "E2E-LEAK-ps 1", "requested_at": "2026-01-01", '
                '"extra": "E2E-LEAK-extra"}',
            },
        ),
        (
            "INSERT INTO ORG.winning_number (id, customer_id, number, year, "
            "claim_secret_encrypted, claim_secret_lookup_hash, created_at) "
            "VALUES (1, 1, 7, 2026, :enc, :hash, :t)",
            {"enc": leak("enc"), "hash": leak("hash")},
        ),
        (
            "INSERT INTO ORG.draw_assignments (id, draw_result_id, item_id, block_id, "
            "winning_number, draw_date, quantity, status, delivery_method, notes, address_snapshot, "
            "pending_change_request, created_at) VALUES (1, 1, 1, 1, 7, '2026-12-01', 1, 'offen', "
            "'Abholung', :no, CAST(:snap AS json), CAST(:pend AS json), :t)",
            {
                "no": leak("assign note"),
                "snap": '{"street": "E2E-LEAK-snap", "city": "E2E-LEAK-sc"}',
                "pend": '{"street": "E2E-LEAK-pend", "postal_code": "E2E-LEAK-9", "x": "E2E-LEAK-x"}',
            },
        ),
    ]
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO public.organizations (id, name, slug, created_at) VALUES (:o, 'V', 'v', :t) "
                "ON CONFLICT DO NOTHING"
            ),
            {"o": org_id, "t": TS},
        )
        for sql, params in stmts:
            conn.execute(
                text(sql.replace("ORG.", f"{org_schema}.")),
                {"t": TS, "o": org_id, **params},
            )
