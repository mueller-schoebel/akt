import io

import openpyxl
import pytest

from app import db
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.org_feature_flag import (
    XLSX_IMPORT_FLAG,
    OrgFeatureFlag,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.tombola.donator_import.api.routes import MAX_UPLOAD_BYTES

HEADER_ROW = [
    "Firma",
    "da?",
    "Ansprech\npartner",
    "E-Mail",
    "Anzahl",
    None,
    "Notizen",
    "Homepage",
    "Wert",
    "Info",
    "min. Tag",
    "max. Tag",
    "Logo",
    "Gutschein gültig bis",
    "Neu 2026",
]


pytestmark = pytest.mark.grant_permissions("donors")


def _enable_feature(app):
    with app.app_context():
        AppSetting.set_bool("xlsx_import_enabled", True)


def _workbook_file(rows: list[tuple]):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "2026"
    ws.append(HEADER_ROW)
    for row in rows:
        ws.append(row)
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def test_status_is_readable_by_a_non_super_admin_org_user(app, client, auth_headers):
    """The org-readable status route must not 403 the way the super-admin toggle does.

    `auth_headers` is a plain org user (no super-admin flag) — this is the
    exact caller that `GET /api/admin/settings/xlsx-import` rejects, which is
    why the import button could never appear for a real org-admin.
    """
    response = client.get("/api/donators/import/status", headers=auth_headers)

    assert response.status_code == 200
    assert response.get_json()["enabled"] is False

    _enable_feature(app)
    response = client.get("/api/donators/import/status", headers=auth_headers)

    assert response.status_code == 200
    assert response.get_json()["enabled"] is True


def test_status_requires_donors_permission(app, client, auth_headers):
    with app.app_context():
        UserPermission.query.filter(UserPermission.feature.like("donors:%")).delete()
        db.session.commit()

    response = client.get("/api/donators/import/status", headers=auth_headers)

    assert response.status_code == 403


def test_preview_returns_draft_donors(app, client, auth_headers):
    _enable_feature(app)
    file_buffer = _workbook_file(
        [
            (
                "Firma 1",
                None,
                None,
                "a@b.example.com",
                2,
                "Buch",
                "Notiz",
                None,
                20,
                None,
                None,
                None,
                None,
                None,
                None,
            )
        ]
    )

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (file_buffer, "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["donors"]) == 1
    assert data["donors"][0]["name"] == "Firma 1"


def test_preview_returns_403_when_feature_disabled(app, client, auth_headers):
    # Feature defaults to disabled — no _enable_feature call.
    file_buffer = _workbook_file(
        [
            (
                "Firma 1",
                None,
                None,
                None,
                1,
                "x",
                "y",
                None,
                10,
                None,
                None,
                None,
                None,
                None,
                None,
            )
        ]
    )

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (file_buffer, "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "import.feature_disabled"


def test_preview_returns_400_for_non_xlsx_file(app, client, auth_headers):
    _enable_feature(app)

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (io.BytesIO(b"not an xlsx"), "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "import.invalid_file"


def test_preview_rejects_a_non_xlsx_extension(app, client, auth_headers):
    _enable_feature(app)

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (io.BytesIO(b"whatever"), "import.csv")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "import.invalid_file"


def test_preview_rejects_an_oversized_upload(app, client, auth_headers):
    _enable_feature(app)
    oversized = io.BytesIO(b"x" * (MAX_UPLOAD_BYTES + 1024))

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (oversized, "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "import.invalid_file"


def test_preview_returns_400_when_sheet_is_missing(app, client, auth_headers):
    _enable_feature(app)
    wb = openpyxl.Workbook()
    wb.active.title = "not-2026"
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (buffer, "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "import.sheet_not_found"


def test_commit_creates_donator_and_item(app, client, auth_headers):
    _enable_feature(app)
    payload = {
        "year": 2026,
        "donors": [
            {
                "name": "Firma 1",
                "email": "a@b.example.com",
                "notes": None,
                "items": [
                    {
                        "name": "Buch",
                        "quantity": 2,
                        "unit_price": 10.0,
                        "notes": "",
                        "raffle_start_day": 1,
                        "raffle_end_day": 24,
                        "value_missing": False,
                        "quantity_missing": False,
                        "merged_row_count": 1,
                    }
                ],
            }
        ],
    }

    response = client.post(
        "/api/donators/import/commit", json=payload, headers=auth_headers
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["donators_created"] == 1
    assert data["items_created"] == 1


def _commit_payload(item: dict) -> dict:
    return {
        "year": 2026,
        "donors": [{"name": "Firma 1", "email": None, "notes": None, "items": [item]}],
    }


@pytest.mark.parametrize(
    ("label", "item"),
    [
        ("missing_required_key", {"quantity": 1, "unit_price": 5.0}),
        (
            "wrong_typed_quantity",
            {"name": "Buch", "quantity": "not-a-number", "unit_price": 5.0},
        ),
    ],
)
def test_commit_returns_400_invalid_payload_for_malformed_items(
    app, client, auth_headers, label, item
):
    """A malformed draft must surface as a translated 400, never an untranslated 500."""
    _enable_feature(app)

    response = client.post(
        "/api/donators/import/commit", json=_commit_payload(item), headers=auth_headers
    )

    assert response.status_code == 400, label
    assert response.get_json()["error_code"] == "import.invalid_payload"


def test_commit_returns_400_invalid_payload_for_non_list_donors(app, client, auth_headers):
    _enable_feature(app)

    response = client.post(
        "/api/donators/import/commit",
        json={"year": 2026, "donors": "not-a-list"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "import.invalid_payload"


def test_commit_returns_403_when_feature_disabled(app, client, auth_headers):
    payload = {
        "year": 2026,
        "donors": [{"name": "Firma 1", "email": None, "notes": None, "items": []}],
    }

    response = client.post(
        "/api/donators/import/commit", json=payload, headers=auth_headers
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "import.feature_disabled"


def _padded_workbook(total_size: int) -> io.BytesIO:
    """A valid workbook grown to exactly ``total_size`` bytes.

    Zip readers locate the archive from its end, so bytes prepended to an
    xlsx are skipped and the workbook still parses.
    """
    workbook = _workbook_file([]).getvalue()
    return io.BytesIO(b"\0" * (total_size - len(workbook)) + workbook)


def test_preview_accepts_a_workbook_at_its_upload_limit(app, client, auth_headers):
    """The route's raised body limit lets a file of exactly MAX_UPLOAD_BYTES through (F-5)."""
    _enable_feature(app)

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (_padded_workbook(MAX_UPLOAD_BYTES), "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 200, response.get_json()


def test_preview_refuses_a_body_far_over_its_limit_with_413(app, client, auth_headers):
    _enable_feature(app)
    oversized = io.BytesIO(b"x" * (MAX_UPLOAD_BYTES + 1024 * 1024))

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (oversized, "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 413
    assert response.get_json()["error_code"] == "request.too_large"


def test_commit_accepts_a_json_body_over_the_global_limit(app, client, auth_headers):
    """The commit body echoes a preview of up to MAX_UPLOAD_BYTES, so it shares that limit."""
    _enable_feature(app)
    donors = [
        {"name": f"Firma {n}", "items": [{"name": "Buch", "quantity": 1, "unit_price": 1.0, "notes": "n" * 2000}]}
        for n in range(600)
    ]

    response = client.post(
        "/api/donators/import/commit",
        json={"donors": donors, "year": 2026},
        headers=auth_headers,
    )

    assert response.status_code == 200, response.get_json()


def _import_state(client, auth_headers) -> tuple[bool, int, int]:
    """Return (status flag, preview status code, commit status code) for the caller's organization."""
    status = client.get("/api/donators/import/status", headers=auth_headers)
    preview = client.post(
        "/api/donators/import/preview",
        data={"file": (_workbook_file([]), "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    commit = client.post(
        "/api/donators/import/commit",
        json={"donors": [{"name": "Firma 1", "items": []}], "year": 2026},
        headers=auth_headers,
    )
    return status.get_json()["enabled"], preview.status_code, commit.status_code


def test_pilot_org_can_import_while_the_global_flag_is_off(app, client, auth_headers, test_organization):
    with app.app_context():
        AppSetting.set_bool(XLSX_IMPORT_FLAG, False)
    assert _import_state(client, auth_headers) == (False, 403, 403)

    with app.app_context():
        OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, test_organization["id"], True)

    assert _import_state(client, auth_headers) == (True, 200, 200)


def test_an_override_of_another_org_changes_nothing(app, client, auth_headers):
    with app.app_context():
        other = Organization(name="Anderer Verein", slug="anderer-verein")
        db.session.add(other)
        db.session.commit()
        OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, other.id, True)

    assert _import_state(client, auth_headers) == (False, 403, 403)


def test_one_org_can_be_switched_off_while_the_global_flag_is_on(app, client, auth_headers, test_organization):
    _enable_feature(app)
    with app.app_context():
        OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, test_organization["id"], False)

    assert _import_state(client, auth_headers) == (False, 403, 403)
