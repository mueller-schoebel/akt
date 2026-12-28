"""Business logic for CustomerAccount registration and login."""

from typing import cast

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import (
    AlreadyExistsError,
    AuthenticationError,
)
from app.core.shared.utils.user_validation import normalize_email
from app.features.audit_broker.domain.audit_login_guard import (
    refuse_audit_password_login,
    refuse_audit_principal_login,
)
from app.features.membership.auth.domain.password_verification import verify_password
from app.features.membership.customer_account.domain.models import CustomerAccount


class CustomerAccountService:
    """Registration and login for Account Mode (HAP-22)."""

    @staticmethod
    def register(email: str, password: str, first_name: str | None = None, last_name: str | None = None) -> CustomerAccount:
        """Create a new CustomerAccount.

        Args:
            email: Login email — must not already be registered.
            password: Plaintext password (hashed before storage).
            first_name: Optional first name.
            last_name: Optional last name.

        Returns:
            The newly created CustomerAccount.

        Raises:
            AlreadyExistsError: If `email` is already registered
                (`error_code="customer_account.email_exists"`).
        """
        existing = CustomerAccount.query.filter_by(email=email).first()
        if existing is not None:
            raise AlreadyExistsError(
                f"Email '{email}' is already registered",
                error_code="customer_account.email_exists",
            )

        account = CustomerAccount(email=email, first_name=first_name, last_name=last_name)
        account.set_password(password)
        db.session.add(account)
        try:
            db.session.commit()
        except IntegrityError as e:
            db.session.rollback()
            raise AlreadyExistsError(
                f"Email '{email}' is already registered",
                error_code="customer_account.email_exists",
            ) from e
        return account

    @staticmethod
    def authenticate(email: str, password: str) -> CustomerAccount:
        """Authenticate a CustomerAccount by email and password.

        Every attempt costs exactly one bcrypt check, even for an unknown
        email (dummy hash) or an audit identity, and every failure is the
        same error, so neither the response nor its timing reveals which
        emails are registered (#1002, same pattern as the staff login, #995).

        Args:
            email: Login email.
            password: Plaintext password to verify.

        Returns:
            The authenticated CustomerAccount.

        Raises:
            AuthenticationError: If no matching account exists, the password
                is wrong, or the account is an audit account
                (`error_code="customer_account.invalid_credentials"` in every case).
        """
        # Registration stores emails normalised by validate_email(); match the same way.
        email = normalize_email(email)
        account = CustomerAccount.query.filter_by(email=email).first()
        password_ok = verify_password(account, password)

        refuse_audit_password_login(email, customer=True)
        if account is not None:
            refuse_audit_principal_login(account)
        if account is None or not password_ok:
            raise AuthenticationError(
                "Invalid email or password",
                error_code="customer_account.invalid_credentials",
            )
        return cast(CustomerAccount, account)
