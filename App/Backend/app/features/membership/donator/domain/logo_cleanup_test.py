"""Tests for removing the logo folders of deleted organizations."""

import os
import uuid

import pytest

from app.features.membership.donator.domain.logo_cleanup import (
    find_leftover_org_logos,
    remove_org_logos,
)


@pytest.fixture
def logos_root(app, monkeypatch, tmp_path):
    """The logo uploads root inside a temp dir (not created yet)."""
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    with app.app_context():
        yield tmp_path / "uploads" / "donator_logos"


def _folder(root, name):
    """Create a logo folder with one file in it."""
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "1.png").write_bytes(b"\x89PNG")
    return folder


def test_removes_only_the_given_organization(logos_root):
    """The organization's folder goes, another organization's folder stays."""
    org_id, other_id = uuid.uuid4(), uuid.uuid4()
    folder = _folder(logos_root, f"org_{org_id}")
    other = _folder(logos_root, f"org_{other_id}")

    remove_org_logos(org_id)

    assert not folder.exists()
    assert (other / "1.png").exists()


def test_missing_folder_is_a_no_op(logos_root):
    """Without a folder nothing fails and nothing is created."""
    remove_org_logos(uuid.uuid4())

    assert not logos_root.exists()


def test_symlinked_folder_is_not_followed(logos_root, tmp_path):
    """A symlink in place of the folder is refused, its target stays."""
    org_id = uuid.uuid4()
    target = _folder(tmp_path, "elsewhere")
    logos_root.mkdir(parents=True)
    os.symlink(target, logos_root / f"org_{org_id}")

    with pytest.raises(OSError):
        remove_org_logos(org_id)

    assert (target / "1.png").exists()


def test_find_leftovers_ignores_known_and_foreign_entries(logos_root, tmp_path):
    """Only real org_<uuid> folders without an organization are reported."""
    known, unknown = uuid.uuid4(), uuid.uuid4()
    _folder(logos_root, f"org_{known}")
    _folder(logos_root, f"org_{unknown}")
    _folder(logos_root, "org_not-a-uuid")
    _folder(logos_root, f"org_{uuid.uuid4().hex}")
    _folder(logos_root, "other")
    (logos_root / f"org_{uuid.uuid4()}").write_bytes(b"a file")
    os.symlink(tmp_path, logos_root / f"org_{uuid.uuid4()}")

    assert find_leftover_org_logos(lambda: {known}) == [unknown]


def test_find_leftovers_without_uploads_root(logos_root):
    """No uploads root means no leftovers."""
    assert find_leftover_org_logos(set) == []
