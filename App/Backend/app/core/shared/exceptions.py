"""Custom exception classes for domain-specific error handling.

This module defines exception classes used throughout the application
to ensure proper error handling patterns as per TRY003/TRY004 rules.

Each exception carries an optional ``error_code``: a stable, machine-readable
identifier (e.g. ``"user.username_exists"``) that the frontend maps to a
translated message. This decouples the user-facing text from the (English)
``message`` used for logs/API consumers. Exceptions raised without an explicit
``error_code`` fall back to a generic per-type default so every error response
still carries a translatable code.
"""


class ValidationError(ValueError):
    """Raised when input validation fails."""

    default_error_code = "validation_error"

    def __init__(
        self,
        message: str,
        fields: dict[str, str] | None = None,
        error_code: str | None = None,
    ) -> None:
        """Initialize ValidationError with structured fields.

        Args:
            message: Exception message.
            fields: Validation errors per field.
            error_code: Stable machine-readable code for frontend translation.
        """
        super().__init__(message)
        self.fields = fields or {}
        self.error_code = error_code or self.default_error_code


class InvalidTypeError(TypeError):
    """Raised when an argument has an invalid type."""

    default_error_code = "invalid_type"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        """Initialize InvalidTypeError.

        Args:
            message: Exception message.
            error_code: Stable machine-readable code for frontend translation.
        """
        super().__init__(message)
        self.error_code = error_code or self.default_error_code


class NotFoundError(ValueError):
    """Raised when a requested resource is not found."""

    default_error_code = "not_found"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        """Initialize NotFoundError.

        Args:
            message: Exception message.
            error_code: Stable machine-readable code for frontend translation.
        """
        super().__init__(message)
        self.error_code = error_code or self.default_error_code


class AlreadyExistsError(ValueError):
    """Raised when attempting to create a duplicate resource."""

    default_error_code = "already_exists"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        """Initialize AlreadyExistsError.

        Args:
            message: Exception message.
            error_code: Stable machine-readable code for frontend translation.
        """
        super().__init__(message)
        self.error_code = error_code or self.default_error_code


class DatabaseError(ValueError):
    """Raised when a database operation fails."""

    default_error_code = "database_error"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        """Initialize DatabaseError.

        Args:
            message: Exception message.
            error_code: Stable machine-readable code for frontend translation.
        """
        super().__init__(message)
        self.error_code = error_code or self.default_error_code


class PermissionError(ValueError):
    """Raised when a user lacks required permissions."""

    default_error_code = "permission_error"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        """Initialize PermissionError.

        Args:
            message: Exception message.
            error_code: Stable machine-readable code for frontend translation.
        """
        super().__init__(message)
        self.error_code = error_code or self.default_error_code


class AuthenticationError(ValueError):
    """Raised when authentication fails."""

    default_error_code = "authentication_error"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        """Initialize AuthenticationError.

        Args:
            message: Exception message.
            error_code: Stable machine-readable code for frontend translation.
        """
        super().__init__(message)
        self.error_code = error_code or self.default_error_code


class LockTimeoutError(AlreadyExistsError):
    """Raised when a row lock was not granted within ``DB_LOCK_TIMEOUT_MS`` (#1049).

    Another operation (typically a running draw) holds the lock and the
    request can be retried. A conflict, so it reuses the 409 handling of
    ``AlreadyExistsError`` instead of the 500 of ``DatabaseError``.
    """

    default_error_code = "database.lock_timeout"


class RetryLaterError(AlreadyExistsError):
    """Raised when an operation is only partly done and must be repeated (#84).

    What was committed stays, and a repeated call finishes the rest. A
    conflict (409), like ``LockTimeoutError``.
    """

    default_error_code = "retry_later"
