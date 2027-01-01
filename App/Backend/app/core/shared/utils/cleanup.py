"""Utility functions for database cleanup operations."""

from datetime import UTC, datetime, timedelta

from app import db
from app.core.shared.utils.db_error_log import log_text
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.user_model import User

# Expired rows stay a little longer. Stored times have no time zone, so a daylight
# saving change (if the database session is not in UTC) or a clock step can move the
# cutoff, and a refresh that overlaps a family revocation can issue a token that
# expires just after the family's marker row.
EXPIRED_TOKEN_MARGIN = timedelta(days=1)


def cleanup_expired_tokens():
    """Delete tokens from the blacklist that expired more than ``EXPIRED_TOKEN_MARGIN`` ago.

    Returns:
        int: Number of tokens deleted.
    """
    try:
        cutoff = datetime.now(UTC) - EXPIRED_TOKEN_MARGIN
        count = TokenBlacklist.query.filter(TokenBlacklist.expires_at < cutoff).delete(synchronize_session=False)
        db.session.commit()
        print(f"Deleted {count} expired token(s) from blacklist")
    except Exception as e:
        db.session.rollback()
        print(f"Error during token cleanup: {log_text(e)}")
        raise
    else:
        return count


def cleanup_old_users(days_old=365):
    """Delete users who haven't logged in for the specified number of days.

    Args:
        days_old (int): Number of days since last login to consider users old.

    Returns:
        int: Number of users deleted.
    """
    try:
        cutoff_date = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=days_old)

        # Find users who haven't logged in recently (or created long ago)
        old_users = User.query.filter(
            db.or_(
                User.last_login < cutoff_date,
                db.and_(User.last_login.is_(None), User.created_at < cutoff_date),
            )
        ).all()

        count = len(old_users)

        if count > 0:
            # Delete old users
            for user in old_users:
                db.session.delete(user)
            db.session.commit()
            print(f"Deleted {count} old user(s)")
        else:
            print("No old users to clean up")
    except Exception as e:
        db.session.rollback()
        print(f"Error during user cleanup: {log_text(e)}")
        raise
    else:
        return count


def cleanup_database(token_days=None, user_days=365):
    """Perform comprehensive database cleanup.

    Args:
        token_days (int, optional): If specified, clean tokens older than this many days.
        user_days (int): Clean users who haven't logged in for this many days.

    Returns:
        dict: Cleanup results.
    """
    results = {}

    try:
        # Clean expired tokens
        if token_days is not None:
            cutoff_date = datetime.now(UTC) - timedelta(days=token_days)
            expired_tokens = TokenBlacklist.query.filter(
                TokenBlacklist.expires_at < cutoff_date
            ).delete()
            results["expired_tokens"] = expired_tokens
        else:
            results["expired_tokens"] = cleanup_expired_tokens()

        # Clean old users
        results["old_users"] = cleanup_old_users(user_days)

        db.session.commit()
        print(f"Database cleanup completed: {results}")
    except Exception as e:
        db.session.rollback()
        print(f"Error during database cleanup: {log_text(e)}")
        raise
    else:
        return results


def get_blacklist_stats():
    """Get statistics about the token blacklist.

    Returns:
        dict: Statistics including total, expired, and active tokens.
    """
    now = datetime.now(UTC)

    total = TokenBlacklist.query.count()
    expired = TokenBlacklist.query.filter(TokenBlacklist.expires_at < now).count()
    active = total - expired

    # Get counts by token type
    # nosec reason (AT-250, review 2027-04-15): B106 false positive, token_type
    # values are token kinds, not credentials.
    access_tokens = TokenBlacklist.query.filter_by(token_type="access").count()  # nosec B106
    refresh_tokens = TokenBlacklist.query.filter_by(token_type="refresh").count()  # nosec B106

    return {
        "total": total,
        "active": active,
        "expired": expired,
        "by_type": {"access": access_tokens, "refresh": refresh_tokens},
    }
