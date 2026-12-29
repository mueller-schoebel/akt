"""Tests for ``flask cleanup-org-logos``."""

import uuid
from datetime import UTC, datetime

import pytest

from app import db
from app.features.membership.organization.domain.organization_model import Organization


@pytest.fixture
def folders(app, test_organization, monkeypatch, tmp_path):
    """Logo folders of an existing and of an unknown organization."""
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    root = tmp_path / "uploads" / "donator_logos"
    known = root / f"org_{test_organization['id']}"
    leftover = root / f"org_{uuid.uuid4()}"
    for folder in (known, leftover):
        folder.mkdir(parents=True)
        (folder / "1.png").write_bytes(b"\x89PNG")
    return known, leftover


def _run(app, *args):
    return app.test_cli_runner().invoke(args=["cleanup-org-logos", *args])


def test_default_is_dry_run(app, folders):
    """Without --execute the leftover is listed, nothing is removed."""
    known, leftover = folders
    result = _run(app)

    assert result.exit_code == 0
    assert "DRY RUN" in result.output
    assert leftover.name in result.output
    assert known.name not in result.output
    assert leftover.exists()


def test_execute_removes_only_leftovers(app, folders):
    """--execute removes the leftover and keeps the existing organization's folder."""
    known, leftover = folders
    result = _run(app, "--execute")

    assert result.exit_code == 0
    assert not leftover.exists()
    assert known.exists()


def test_soft_deleted_organization_keeps_its_folder(app, folders, test_organization):
    """A soft-deleted organization can be restored, so its folder stays."""
    known, _ = folders
    with app.app_context():
        organization = db.session.get(Organization, test_organization["id"])
        organization.deleted_at = datetime.now(UTC).replace(tzinfo=None)
        db.session.commit()

    assert _run(app, "--execute").exit_code == 0
    assert known.exists()


def test_refuses_without_any_organization(app, folders, monkeypatch):
    """An empty organization table hints at the wrong database: nothing is removed."""
    known, leftover = folders
    monkeypatch.setattr("app.core.cli.logo_commands._organization_ids", set)
    result = _run(app, "--execute")

    assert result.exit_code != 0
    assert known.exists() and leftover.exists()


def test_failed_removal_is_reported(app, folders, monkeypatch):
    """A folder that cannot be removed leads to a non-zero exit code."""
    _, leftover = folders

    def denied(_organization_id):
        raise PermissionError("read-only disk")

    monkeypatch.setattr("app.core.cli.logo_commands.remove_org_logos", denied)
    result = _run(app, "--execute")

    assert result.exit_code != 0
    assert leftover.name in result.output
