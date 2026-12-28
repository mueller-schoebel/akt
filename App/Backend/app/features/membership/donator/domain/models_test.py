"""Tests for the Donator model."""

from app.features.membership.donator.domain.models import Donator


def test_donator_new_columns_default_to_none():
    donator = Donator(name="Test Donator")
    assert donator.website_url is None
    assert donator.logo_path is None


def test_donator_to_dict_includes_website_url_and_has_logo_false_when_no_logo():
    donator = Donator(name="Test Donator")
    data = donator.to_dict()
    assert data["website_url"] is None
    assert data["has_logo"] is False


def test_donator_to_dict_has_logo_true_when_logo_path_set():
    donator = Donator(name="Test Donator", logo_path="org_abc/1.png")
    data = donator.to_dict()
    assert data["has_logo"] is True
    assert "logo_path" not in data  # never expose the raw path
