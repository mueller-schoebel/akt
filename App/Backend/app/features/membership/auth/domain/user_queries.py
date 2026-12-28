"""Read-only user lookups.

Split out of ``user_service.py`` (which keeps mutation-side operations) to
stay under this project's 200-line-per-file convention — mirrors the
Queries/Service split already used for items (``item_queries.py`` vs
``item_service.py``).
"""

from sqlalchemy.orm import selectinload

from app import db
from app.core.shared.utils.like_escape import ilike_contains
from app.core.shared.utils.sorting import SortableFields, apply_sort
from app.features.membership.auth.domain.user_model import User

USER_SORTABLE_FIELDS: SortableFields = {
    "username": User.username,
    "email": User.email,
    "role": User.role,
    "created_at": User.created_at,
    "is_active": User.is_active,
}


class UserQueries:
    """Read-only lookups for users."""

    @staticmethod
    def get_user_by_id(user_id, organization_id=None):
        """Get user by ID.

        Args:
            user_id: The user's id.
            organization_id: If given, only return the user if it belongs
                to this organization — anything else is treated as not
                found, so a caller scoped to one org can never learn
                whether a given id exists in a DIFFERENT org. Omitted by
                self-service call sites (a user always may look up their
                own record) and by trusted CLI tooling; required by the
                admin user-management routes.
        """
        user = db.session.get(User, user_id)
        if (
            organization_id is not None
            and user is not None
            and str(user.organization_id) != str(organization_id)
        ):
            return None
        return user

    @staticmethod
    def get_user_by_username(username):
        """Get user by username."""
        return User.query.filter_by(username=username).first()

    @staticmethod
    def get_user_by_email(email):
        """Get user by email."""
        return User.query.filter_by(email=email).first()

    @staticmethod
    def get_all_users(
        include_inactive=False,
        page=None,
        per_page=None,
        search=None,
        organization_id=None,
        role=None,
        is_active=None,
        sort_by=None,
        sort_order=None,
    ):
        """Get all users with optional pagination, search, filters and sort.

        Args:
            include_inactive: Whether to include deactivated users. Ignored
                if `is_active` is given — that becomes the exact filter.
            page: Page number, if paginating.
            per_page: Page size, if paginating.
            search: Optional username/email search term.
            organization_id: If given, scope results to this organization
                only. Omitted by trusted CLI tooling (which legitimately
                lists across every org); required by the admin
                user-management routes, which must never let one org's
                admin see another org's users.
            role: If given, filter to exactly this role ("user"/"admin").
            is_active: If given, filter to exactly this active state —
                takes precedence over `include_inactive`.
            sort_by: Field to sort by (see USER_SORTABLE_FIELDS); falls back
                to database/PK order if None or unrecognized.
            sort_order: "asc" or "desc".
        """
        # Every caller of get_all_users feeds its results into to_dict(),
        # which reads .permissions — eager-load it here so a page of N
        # users doesn't cost N extra per-user queries.
        query = User.query.options(selectinload(User.permissions))
        if organization_id is not None:
            query = query.filter_by(organization_id=organization_id)
        if is_active is not None:
            query = query.filter_by(is_active=is_active)
        elif not include_inactive:
            query = query.filter_by(is_active=True)
        if role is not None:
            query = query.filter_by(role=role)

        if search:
            query = query.filter(
                db.or_(ilike_contains(User.username, search), ilike_contains(User.email, search))
            )

        if sort_by is not None:
            query = apply_sort(query, USER_SORTABLE_FIELDS, sort_by, sort_order, default=User.id)

        if page is not None and per_page is not None:
            pagination = query.paginate(page=page, per_page=per_page, error_out=False)
            pagination_info = {
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
                "pages": pagination.pages,
                "has_next": pagination.has_next,
                "has_prev": pagination.has_prev,
            }
            return pagination.items, pagination_info
        else:
            users = query.all()
            return users, len(users)
