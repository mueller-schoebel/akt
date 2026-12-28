"""Authentication service - Business logic for authentication and token management."""

from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.metrics.business_metrics import login_attempts_total
from app.core.shared.exceptions import AuthenticationError
from app.features.audit_broker.domain.audit_login_guard import (
    refuse_audit_password_login,
    refuse_audit_principal_login,
)
from app.features.membership.auth.domain.password_verification import verify_password
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_issuance import generate_tokens
from app.features.membership.auth.domain.token_rotation import rotate_refresh_token
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


class AuthService:
    """Service class for authentication operations."""

    @staticmethod
    def authenticate_user(username, password, org_slug=None):
        """Authenticate a User (scoped to org_slug) or a SuperAdmin (org_slug omitted).

        Records `tombola_login_attempts_total` (labelled by principal type
        and `success`/the raised exception's `error_code`) — see
        `app/core/metrics/business_metrics.py`.

        Args:
            username: Username or email.
            password: Plaintext password to verify.
            org_slug: Organization slug to scope the lookup to. When omitted,
                authenticates against SuperAdmin instead of User — this is
                the deliberate signal distinguishing the two login paths (no
                post-login organization picker, which would leak which orgs
                a username exists in).

        Returns:
            The authenticated User (org_slug given) or SuperAdmin (org_slug omitted).

        Raises:
            AuthenticationError: If no matching, active, correctly-passworded
                principal is found for the given path.
        """
        principal_type = "user" if org_slug else "super_admin"
        try:
            principal = AuthService._authenticate(username, password, org_slug)
        except AuthenticationError as exc:
            login_attempts_total.labels(
                principal_type=principal_type, result=exc.error_code
            ).inc()
            raise
        else:
            login_attempts_total.labels(
                principal_type=principal_type, result="success"
            ).inc()
            return principal

    @staticmethod
    def _authenticate(username, password, org_slug=None):
        """Run the actual authentication logic; see `authenticate_user` for the instrumented entry point.

        Every attempt costs one bcrypt check, even for an unknown organization
        or account (dummy hash), and a deactivated account is only reported
        after the correct password. Otherwise every failure is the same
        ``auth.invalid_credentials``, so the login reveals no accounts (#995).
        """
        principal = (
            AuthService._find_org_user(username, org_slug)
            if org_slug
            else AuthService._find_super_admin(username)
        )
        password_ok = verify_password(principal, password)

        refuse_audit_password_login(username, org_slug)
        if principal is not None:
            refuse_audit_principal_login(principal, org_slug)
        if principal is None or not password_ok:
            raise AuthenticationError(
                "Invalid username or password", error_code="auth.invalid_credentials"
            )

        if isinstance(principal, User):
            if not principal.is_active:
                raise AuthenticationError(
                    "Account is deactivated", error_code="auth.account_deactivated"
                )
            principal.last_login = datetime.now(UTC)
            db.session.commit()
        return principal

    @staticmethod
    def _find_org_user(username, org_slug):
        """Return the User with this username or e-mail in the live org ``org_slug``, or None."""
        organization = Organization.query.filter_by(slug=org_slug, deleted_at=None).first()
        if not organization:
            return None
        user = User.query.filter_by(username=username, organization_id=organization.id).first()
        if not user and username != username.lower():
            # New usernames are stored lowercase (F-13); legacy mixed-case rows match exactly above.
            user = User.query.filter_by(username=username.lower(), organization_id=organization.id).first()
        if not user:
            user = User.query.filter_by(email=username, organization_id=organization.id).first()
        return user

    @staticmethod
    def _find_super_admin(username):
        """Return the SuperAdmin with this username or e-mail, or None."""
        super_admin = SuperAdmin.query.filter_by(username=username).first()
        if not super_admin:
            super_admin = SuperAdmin.query.filter_by(email=username).first()
        return super_admin

    # Mints the access/refresh pair for any principal type — see token_issuance.py.
    generate_tokens = staticmethod(generate_tokens)

    @staticmethod
    def revoke_token(jti, token_type, expires_at, user_id=None, customer_account_id=None, family_id=None):
        """Add a token to the DB-backed revocation blacklist (DSGVO-32-02).

        Args:
            jti: The token's unique JWT ID claim.
            token_type: ``"access"`` or ``"refresh"``.
            expires_at: When the token itself expires (for later cleanup).
            user_id: The revoking User's id. Omit for a SuperAdmin/CustomerAccount token.
            customer_account_id: The revoking CustomerAccount's id. Omit otherwise.
            family_id: The token's session family (``fid`` claim), if it has one.

        Returns:
            True if the token was newly blacklisted, False if it already was.
        """
        if TokenBlacklist.is_jti_blacklisted(jti):
            return False

        blacklisted_token = TokenBlacklist(
            jti=jti,
            token_type=token_type,
            user_id=user_id,
            customer_account_id=customer_account_id,
            family_id=family_id,
            expires_at=expires_at,
        )

        db.session.add(blacklisted_token)
        try:
            db.session.commit()
        except IntegrityError:
            # Lost a race against a concurrent revocation of the same jti
            # (e.g. two parallel refreshes presenting one refresh token).
            db.session.rollback()
            return False
        return True

    # Refresh-token rotation (revoke-old + issue-new), see token_rotation.py.
    rotate_refresh_token = staticmethod(rotate_refresh_token)

    @staticmethod
    def is_token_revoked(jti):
        """Check if token is revoked."""
        return TokenBlacklist.is_jti_blacklisted(jti)

    @staticmethod
    def cleanup_expired_tokens():
        """Remove expired tokens from blacklist (cleanup job)."""
        TokenBlacklist.query.filter(
            TokenBlacklist.expires_at < datetime.now(UTC)
        ).delete()
        db.session.commit()
