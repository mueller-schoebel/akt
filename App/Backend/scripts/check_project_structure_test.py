import importlib.util, pathlib, sys

_spec = importlib.util.spec_from_file_location(
    "cps", pathlib.Path(__file__).with_name("check_project_structure.py")
)
cps = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(cps)


def _mk(base, rel, body="x = 1\n"):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body)
    return p


def test_flags_old_test_naming_and_tests_dir(tmp_path):
    app = tmp_path / "app"
    _mk(app, "features/item/domain/__init__.py", "")
    _mk(app, "features/item/domain/item_service.py")
    _mk(app, "features/item/domain/test_item_service.py")  # BE-1: old naming
    _mk(app, "features/item/domain/item_service_test.py")  # ok
    _mk(app, "features/item/tests/extra_test.py")           # BE-1: tests dir
    v = "\n".join(cps.find_violations(app))
    assert "BE-1" in v and "test_item_service.py" in v
    assert "tests" in v


def test_flags_module_outside_api_domain_and_missing_init(tmp_path):
    app = tmp_path / "app"
    _mk(app, "features/draw/__init__.py", "")
    _mk(app, "features/draw/draw_service.py")   # BE-2: not under api/ or domain/
    _mk(app, "features/draw/domain/model.py")   # BE-3: dir has .py, no __init__
    v = "\n".join(cps.find_violations(app))
    assert "BE-2" in v and "draw_service.py" in v
    assert "BE-3" in v and "domain" in v


def test_clean_tree_and_ignore_marker(tmp_path):
    app = tmp_path / "app"
    _mk(app, "features/item/__init__.py", "")
    _mk(app, "features/item/domain/__init__.py", "")
    _mk(app, "features/item/domain/item_service.py")
    _mk(app, "features/item/domain/item_service_test.py")
    _mk(app, "core/__init__.py", "")
    _mk(app, "legacy/test_old.py", "# STRUCTURE_IGNORE: legacy\nx = 1\n")  # skipped
    assert cps.find_violations(app) == []
