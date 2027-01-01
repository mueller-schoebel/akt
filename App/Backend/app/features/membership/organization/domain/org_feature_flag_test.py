"""Tests for the per-organization override of global feature flags (#48)."""

import uuid

import pytest

from app import db
from app.core.anonymize import config as anonymize_config
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.org_feature_flag import (
    ORG_FLAG_DEFAULTS,
    XLSX_IMPORT_FLAG,
    OrgFeatureFlag,
)

ORG_A = uuid.UUID("aaaaaaaa-0000-4000-8000-000000000001")
ORG_B = uuid.UUID("bbbbbbbb-0000-4000-8000-000000000002")


@pytest.fixture(autouse=True)
def _context(app):
    with app.app_context():
        yield


@pytest.mark.parametrize("global_value", [True, False])
def test_without_an_override_the_global_value_applies(global_value):
    AppSetting.set_bool(XLSX_IMPORT_FLAG, global_value)

    assert OrgFeatureFlag.is_enabled(XLSX_IMPORT_FLAG, ORG_A) is global_value


def test_without_any_row_the_flag_is_off_as_before():
    assert OrgFeatureFlag.is_enabled(XLSX_IMPORT_FLAG, ORG_A) is False


@pytest.mark.parametrize("override", [True, False])
def test_an_override_beats_the_global_value_for_that_org_only(override):
    AppSetting.set_bool(XLSX_IMPORT_FLAG, not override)

    assert OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_A, override) is None

    assert OrgFeatureFlag.is_enabled(XLSX_IMPORT_FLAG, ORG_A) is override
    assert OrgFeatureFlag.is_enabled(XLSX_IMPORT_FLAG, ORG_B) is not override


def test_set_override_returns_the_previous_override_and_none_clears_it():
    AppSetting.set_bool(XLSX_IMPORT_FLAG, True)
    OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_A, False)

    assert OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_A, True) is False
    assert OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_A, None) is True
    assert OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_A, None) is None
    assert OrgFeatureFlag.is_enabled(XLSX_IMPORT_FLAG, ORG_A) is True
    assert db.session.query(AppSetting).count() == 1


def test_overrides_lists_every_org_with_an_override():
    AppSetting.set_bool(XLSX_IMPORT_FLAG, True)
    OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_A, False)
    OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_B, True)

    assert OrgFeatureFlag.overrides(XLSX_IMPORT_FLAG) == {ORG_A: False, ORG_B: True}


def test_delete_overrides_removes_only_the_rows_of_that_org():
    AppSetting.set_bool(XLSX_IMPORT_FLAG, False)
    OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_A, True)
    OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, ORG_B, True)

    OrgFeatureFlag.delete_overrides(ORG_A)
    db.session.commit()

    assert OrgFeatureFlag.overrides(XLSX_IMPORT_FLAG) == {ORG_B: True}
    assert AppSetting.get_bool(XLSX_IMPORT_FLAG, default=True) is False


def test_an_unregistered_flag_is_refused():
    with pytest.raises(KeyError):
        OrgFeatureFlag.is_enabled("demo_feature_enabled", ORG_A)
    with pytest.raises(KeyError):
        OrgFeatureFlag.set_override("demo_feature_enabled", ORG_A, True)


def test_every_overridable_flag_is_known_to_the_anonymizer():
    assert set(ORG_FLAG_DEFAULTS) == anonymize_config.APP_SETTINGS_ORG_OVERRIDE_FLAGS
