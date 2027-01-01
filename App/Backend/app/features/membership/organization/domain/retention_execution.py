"""Executed retention run for one organization (AT-208, completed by #861).

Split out of ``retention_service`` (200-line convention): the ordered
commits across the org schema and the shared portal tables, logo-file
removal, the dry-run portal preview and the audit log lines.
"""

import logging
import uuid
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session

from app import db
from app.features.membership.organization.domain.retention_anonymizer import (
    anonymize_customers,
    anonymize_donators,
    anonymized_with_portal_link,
    portal_links,
    unlink_portal_accounts,
)
from app.features.membership.organization.domain.retention_candidates import (
    RetentionCandidates,
)
from app.features.membership.organization.domain.retention_logos import (
    anonymized_with_logo,
    clear_logo_paths,
    logo_paths,
    remove_logo_files,
)
from app.features.membership.organization.domain.retention_portal import (
    release_portal_accounts,
)

audit_logger = logging.getLogger("retention.audit")


@dataclass
class RetentionResult:
    """Outcome of one organization's retention run.

    Attributes:
        organization_id: The organization.
        customers: Customers affected (anonymized, or would be in a dry run).
        donators: Donors affected.
        customers_blocked_open_prize: Expired customers spared (open prize).
        executed: True if data was changed, False for a dry run.
        portal_links_removed: Portal account links to this org removed (or
            that would be, in a dry run).
        portal_accounts_deleted: Portal accounts deleted because nothing else
            refers to them. In a dry run a lower bound: an account whose
            customers are due in several organizations is kept by each of them
            in turn, but a real run deletes it with the last one.
        portal_accounts_unchecked: Portal accounts left in place because
            another organization could not be checked; the next run retries.
        logo_files_failed: Logo files that could not be deleted (0 in a dry
            run, which does not try).
    """

    organization_id: uuid.UUID
    customers: int
    donators: int
    customers_blocked_open_prize: int
    executed: bool
    portal_links_removed: int = 0
    portal_accounts_deleted: int = 0
    portal_accounts_unchecked: int = 0
    logo_files_failed: int = 0


def preview_retention(
    session: Session, organization_id: uuid.UUID, found: RetentionCandidates
) -> RetentionResult:
    """Count what an executed run would change, without changing anything.

    Args:
        session: Session of the organization.
        organization_id: The organization's UUID.
        found: The candidates of this run.

    Returns:
        The dry-run counts, including portal links and accounts.
    """
    accounts = portal_links(
        session, anonymized_with_portal_link(session) + found.customer_ids
    )
    released = release_portal_accounts(
        organization_id, accounts.values(), False, accounts.keys()
    )
    return RetentionResult(
        organization_id,
        len(found.customer_ids),
        len(found.donator_ids),
        found.customers_blocked_open_prize,
        False,
        released.links_removed,
        len(released.deleted_account_ids),
        len(released.unverifiable_account_ids),
    )


class _Committable(Protocol):
    """Anything with ``commit()``: an org Session or ``db.session``."""

    def commit(self) -> None:
        """Commit the current transaction."""


def _commit(session: "_Committable", step: str, organization_id: uuid.UUID) -> None:
    """Commit one step; on failure log which steps already completed."""
    try:
        session.commit()
    except Exception:
        audit_logger.exception(
            "retention: commit failed, earlier steps stay committed and the next run resumes",
            extra={"organization_id": str(organization_id), "failed_step": step},
        )
        raise


def execute_retention(
    session: Session,
    organization_id: uuid.UUID,
    found: RetentionCandidates,
    customer_months: int,
    donor_months: int,
) -> RetentionResult:
    """Anonymize, release portal accounts, remove logo files, unlink.

    Three commits in this order, so a failure in between is healed by the
    next run instead of orphaning data: (1) the org schema is scrubbed but
    keeps ``portal_account_id`` and ``logo_path``; (2) the shared schema's
    portal links/accounts are released; (3) logo files are removed and the
    org schema's ``portal_account_id`` and the removed files' ``logo_path``
    are cleared. Customers/donors anonymized earlier that still carry a
    portal link or logo path (an interrupted run, a failed file removal)
    are picked up again. The ids of the people are logged right after the first
    commit ("retention applied"), the end of all steps separately ("retention
    run completed").

    Args:
        session: Session of the organization.
        organization_id: The organization's UUID.
        found: The locked candidates of this run (``lock_candidates``).
        customer_months: Effective customer retention (audit log).
        donor_months: Effective donor retention (audit log).

    Returns:
        The executed run's counts.
    """
    to_unlink = anonymized_with_portal_link(session) + found.customer_ids
    logos = logo_paths(session, anonymized_with_logo(session) + found.donator_ids)
    anonymize_customers(session, found.customer_ids)
    anonymize_donators(session, found.donator_ids)
    _commit(session, "1-org-scrub", organization_id)
    # Logged at once: these people are anonymized, whatever happens in the later steps.
    audit_logger.info(
        "retention applied",
        extra={
            "organization_id": str(organization_id),
            "customer_ids": found.customer_ids,
            "donator_ids": found.donator_ids,
            "customer_months": customer_months,
            "donor_months": donor_months,
        },
    )
    accounts = portal_links(session, to_unlink)
    try:
        released = release_portal_accounts(
            organization_id, accounts.values(), released_customer_ids=accounts.keys()
        )
    except Exception:
        db.session.rollback()
        audit_logger.exception(
            "retention: portal step failed after the org scrub committed",
            extra={"organization_id": str(organization_id), "failed_step": "2-portal"},
        )
        raise
    _commit(db.session, "2-portal", organization_id)
    removed_logos, failed_logos = remove_logo_files(organization_id, logos)
    # Unverifiable accounts keep their link and portal id: the next run retries (#84).
    pending = set(released.unverifiable_account_ids)
    unlink_portal_accounts(session, [c for c, a in accounts.items() if a not in pending])
    clear_logo_paths(session, removed_logos)
    _commit(session, "3-unlink", organization_id)
    audit_logger.info(
        "retention run completed",
        extra={
            "organization_id": str(organization_id),
            "portal_links_removed": released.links_removed,
            "deleted_account_ids": [str(a) for a in released.deleted_account_ids],
            "unverifiable_account_ids": [str(a) for a in released.unverifiable_account_ids],
            "logo_files_failed_donator_ids": failed_logos,
        },
    )
    return RetentionResult(
        organization_id,
        len(found.customer_ids),
        len(found.donator_ids),
        found.customers_blocked_open_prize,
        True,
        released.links_removed,
        len(released.deleted_account_ids),
        len(released.unverifiable_account_ids),
        len(failed_logos),
    )
