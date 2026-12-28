"""Tests for DemoOrgService.get_or_create_demo_org (AT-152 Task 4).

Exercises the singleton demo-org lookup/create/seed lifecycle against a
real Postgres database — including a concrete, barrier-synchronized proof
that the partial unique index (``ix_one_active_demo_org``, Task 1) actually
prevents two concurrent callers from ever ending up with two demo orgs.
"""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.demo_org_service import (
    DemoOrgService,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class TestGetOrCreateDemoOrg:
    """Test cases for DemoOrgService.get_or_create_demo_org."""

    def test_creates_and_seeds_a_new_demo_org_when_none_exists(self, app):
        """No demo org exists: creates one, seeded, and returns it."""
        with app.app_context():
            organization = DemoOrgService.get_or_create_demo_org()

            try:
                assert organization.is_demo is True
                assert organization.deleted_at is None
                # HAP-49: the demo org exists to showcase the customer PWA,
                # so it must not need a manual Super-Admin opt-in like every
                # other (non-demo) org does.
                assert organization.pwa_enabled is True

                users = User.query.filter_by(organization_id=organization.id).all()
                assert len(users) == 1

                engine = get_org_engine(organization.id)
                with engine.connect() as conn:
                    donator_count = conn.execute(
                        text("SELECT COUNT(*) FROM donators")
                    ).scalar()
                    customer_count = conn.execute(
                        text("SELECT COUNT(*) FROM customer")
                    ).scalar()
                assert donator_count == 10
                assert customer_count == 30
            finally:
                self._cleanup(organization)

    def test_pwa_disabled_when_platform_default_setting_is_off(self, app):
        """AT-233: demo_org_pwa_default_enabled=False creates the demo org with pwa_enabled False."""
        with app.app_context():
            AppSetting.set_bool("demo_org_pwa_default_enabled", False)
            organization = DemoOrgService.get_or_create_demo_org()
            try:
                assert organization.is_demo is True
                assert organization.pwa_enabled is False
            finally:
                self._cleanup(organization)
                db.session.query(AppSetting).filter_by(
                    key="demo_org_pwa_default_enabled"
                ).delete()
                db.session.commit()

    def test_changing_default_does_not_alter_existing_demo_org(self, app):
        """AT-233: an already-existing demo org keeps its pwa_enabled when the default changes."""
        with app.app_context():
            organization = DemoOrgService.get_or_create_demo_org()
            try:
                assert organization.pwa_enabled is True
                AppSetting.set_bool("demo_org_pwa_default_enabled", False)
                again = DemoOrgService.get_or_create_demo_org()
                assert again.id == organization.id
                assert again.pwa_enabled is True
            finally:
                self._cleanup(organization)
                db.session.query(AppSetting).filter_by(
                    key="demo_org_pwa_default_enabled"
                ).delete()
                db.session.commit()

    def test_returns_same_org_on_second_call_without_reseeding(self, app):
        """A demo org already exists: second call returns it, no re-seed, no new row."""
        with app.app_context():
            first = DemoOrgService.get_or_create_demo_org()

            try:
                second = DemoOrgService.get_or_create_demo_org()

                assert second.id == first.id

                demo_orgs = Organization.query.filter_by(is_demo=True).all()
                assert len(demo_orgs) == 1

                engine = get_org_engine(first.id)
                with engine.connect() as conn:
                    donator_count = conn.execute(
                        text("SELECT COUNT(*) FROM donators")
                    ).scalar()
                assert donator_count == 10  # unchanged, not doubled
            finally:
                self._cleanup(first)

    def test_concurrent_calls_produce_exactly_one_demo_org(self, app):
        """The concrete concurrency proof.

        A ``threading.Barrier`` forces every thread to pass the "does a demo
        org already exist?" check at (as close to) the same instant as
        possible before any of them commit, maximizing the chance of
        exposing the race the partial unique index is meant to close. If the
        index (or this service's IntegrityError handling) did not work,
        multiple ``Organization`` rows with ``is_demo=True`` could exist
        afterward, or one of the threads could raise instead of returning a
        valid org.
        """
        thread_count = 5
        barrier = threading.Barrier(thread_count)
        organization_ids_by_thread = []

        def _call_from_thread():
            barrier.wait()
            with app.app_context():
                organization = DemoOrgService.get_or_create_demo_org()
                return organization.id

        with ThreadPoolExecutor(max_workers=thread_count) as executor:
            futures = [
                executor.submit(_call_from_thread) for _ in range(thread_count)
            ]
            organization_ids_by_thread = [future.result() for future in futures]

        with app.app_context():
            try:
                demo_orgs = Organization.query.filter_by(is_demo=True).all()
                assert len(demo_orgs) == 1

                first_id = organization_ids_by_thread[0]
                assert all(
                    org_id == first_id for org_id in organization_ids_by_thread
                )
                assert demo_orgs[0].id == first_id
            finally:
                # Clean up every is_demo row found, not just demo_orgs[0]: if
                # the len(demo_orgs) == 1 assertion above ever fails (i.e.
                # the very race this test exists to catch), leaving the
                # extra row(s) behind would permanently wedge every later
                # test's get_or_create_demo_org() call in its "rare double-
                # race" retry loop (demo_org_service.py's recursive retry
                # when the winner it expects to find has since vanished) —
                # turning one flaky assertion into an unbounded hang for the
                # rest of the session instead of a single clean failure.
                for demo_org in demo_orgs:
                    self._cleanup(demo_org)

    def test_soft_deleted_demo_org_does_not_block_a_new_one(self, app):
        """A previously soft-deleted demo org frees the singleton slot."""
        with app.app_context():
            old_demo = DemoOrgService.get_or_create_demo_org()
            old_demo.deleted_at = datetime.now(UTC).replace(tzinfo=None)
            db.session.commit()

            new_demo = DemoOrgService.get_or_create_demo_org()

            try:
                assert new_demo.id != old_demo.id
                assert new_demo.is_demo is True
                assert new_demo.deleted_at is None
            finally:
                self._cleanup(new_demo)
                # old_demo is soft-deleted (not hard-deleted) by this test,
                # so its schema/row still need the normal cleanup too.
                self._cleanup(old_demo)

    @staticmethod
    def _cleanup(organization):
        """Drop a test org's schema, dispose its engine, and delete its rows.

        Mirrors the established ``_cleanup()`` pattern in
        ``test_organization_service.py``. Safe to call on an org whose
        schema/row was already removed (e.g. by a prior cleanup call in the
        same test) since every step here tolerates "already gone".
        """
        schema_name = organization.schema_name
        engine = get_org_engine(organization.id)
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(organization.id)
        User.query.filter_by(organization_id=organization.id).delete()
        db.session.delete(organization)
        db.session.commit()
