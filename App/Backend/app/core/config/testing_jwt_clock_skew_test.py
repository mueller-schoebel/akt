"""The test app tolerates a backwards step of the host clock, production does not (issue #96).

PyJWT rejects a token whose ``iat`` is later than the verifying clock. ``iat`` and the check
both read the wall clock, so a clock that is stepped back between login and request (seen on
a WSL2 host, 0.4 to 2 s) turns a valid token into a 401. A clock step cannot be produced in a
test, so the tokens here carry an ``iat`` that is ahead by the same amount.
"""

import time

import pytest
from flask_jwt_extended import create_access_token, decode_token
from jwt import ExpiredSignatureError, ImmatureSignatureError

from app.core.config.config import Config, ProductionConfig, TestingConfig


def test_token_issued_before_a_backwards_clock_step_is_accepted(app):
    with app.app_context():
        token = create_access_token(identity="1", additional_claims={"iat": int(time.time()) + 2})

        assert decode_token(token)["sub"] == "1"


def test_leeway_stays_small(app):
    with app.app_context():
        future = create_access_token(identity="1", additional_claims={"iat": int(time.time()) + 60})
        with pytest.raises(ImmatureSignatureError):
            decode_token(future)

        expired = create_access_token(identity="1", additional_claims={"exp": int(time.time()) - 10})
        with pytest.raises(ExpiredSignatureError):
            decode_token(expired)


def test_only_the_testing_config_has_leeway():
    assert TestingConfig.JWT_DECODE_LEEWAY > 0
    for config in (Config, ProductionConfig):
        assert not getattr(config, "JWT_DECODE_LEEWAY", 0)
