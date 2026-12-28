"""Tests for the AppSetting model."""

from app import db
from app.features.membership.organization.domain.app_setting_model import AppSetting


class TestAppSettingGetBool:
    """Test cases for AppSetting.get_bool."""

    def test_returns_default_when_key_does_not_exist(self, app):
        """Test that an unset key falls back to the given default."""
        with app.app_context():
            assert AppSetting.get_bool("does_not_exist", default=True) is True
            assert AppSetting.get_bool("does_not_exist", default=False) is False


class TestAppSettingSetBool:
    """Test cases for AppSetting.set_bool."""

    def test_set_bool_persists_and_get_bool_reflects_it(self, app):
        """Test that set_bool persists a value get_bool then reads back."""
        with app.app_context():
            AppSetting.set_bool("demo_feature_enabled", False)

            assert AppSetting.get_bool("demo_feature_enabled", default=True) is False

            db.session.query(AppSetting).filter_by(
                key="demo_feature_enabled"
            ).delete()
            db.session.commit()

    def test_set_bool_twice_updates_in_place(self, app):
        """Test that calling set_bool twice on the same key updates the row
        rather than raising a duplicate-primary-key error.
        """
        with app.app_context():
            AppSetting.set_bool("demo_feature_enabled", True)
            AppSetting.set_bool("demo_feature_enabled", False)

            assert AppSetting.get_bool("demo_feature_enabled", default=True) is False
            assert (
                db.session.query(AppSetting)
                .filter_by(key="demo_feature_enabled")
                .count()
                == 1
            )

            db.session.query(AppSetting).filter_by(
                key="demo_feature_enabled"
            ).delete()
            db.session.commit()


class TestAppSettingGetInt:
    """Test cases for AppSetting.get_int."""

    def test_returns_default_when_key_does_not_exist(self, app):
        """Test that an unset key falls back to the given default."""
        with app.app_context():
            assert AppSetting.get_int("does_not_exist", default=60) == 60


class TestAppSettingSetInt:
    """Test cases for AppSetting.set_int."""

    def test_set_int_persists_and_get_int_reflects_it(self, app):
        """Test that set_int persists a value get_int then reads back."""
        with app.app_context():
            AppSetting.set_int("demo_org_lifetime_minutes", 30)

            assert (
                AppSetting.get_int("demo_org_lifetime_minutes", default=60) == 30
            )

            db.session.query(AppSetting).filter_by(
                key="demo_org_lifetime_minutes"
            ).delete()
            db.session.commit()

    def test_set_int_twice_updates_in_place(self, app):
        """Test that calling set_int twice on the same key updates the row
        rather than raising a duplicate-primary-key error.
        """
        with app.app_context():
            AppSetting.set_int("demo_org_lifetime_minutes", 30)
            AppSetting.set_int("demo_org_lifetime_minutes", 15)

            assert (
                AppSetting.get_int("demo_org_lifetime_minutes", default=60) == 15
            )
            assert (
                db.session.query(AppSetting)
                .filter_by(key="demo_org_lifetime_minutes")
                .count()
                == 1
            )

            db.session.query(AppSetting).filter_by(
                key="demo_org_lifetime_minutes"
            ).delete()
            db.session.commit()
