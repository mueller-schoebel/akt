"""POST /api/auth/register is rate-limited like POST /api/auth/login (AT-348).

Registration is unauthenticated and creates a user per call, so without a
limit it was a free account-spam and password-hashing CPU sink whenever
REGISTRATION_ENABLED is on (dev/test, demo setups).
"""


def _register(client, n):
    return client.post(
        "/api/auth/register",
        json={
            "username": f"spam{n}",
            "email": f"spam{n}@example.com",
            "password": "SpamPass123!",
        },
    )


def test_register_is_rate_limited_after_five_attempts(client, db_session):
    statuses = [_register(client, n).status_code for n in range(6)]
    assert statuses[:5] == [201] * 5
    assert statuses[5] == 429


def test_register_limit_also_counts_rejected_attempts(client, db_session):
    for n in range(5):
        weak = client.post(
            "/api/auth/register",
            json={
                "username": f"weak{n}",
                "email": f"weak{n}@example.com",
                "password": "weak",
            },
        )
        assert weak.status_code == 400
    assert _register(client, 99).status_code == 429
