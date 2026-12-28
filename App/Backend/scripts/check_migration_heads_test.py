import importlib.util
import pathlib

_spec = importlib.util.spec_from_file_location(
    "cmh", pathlib.Path(__file__).with_name("check_migration_heads.py")
)
cmh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cmh)


def _rev(versions, rev, down=None, label=None):
    labels = f"('{label}',)" if label else "None"
    down_repr = repr(down) if down else "None"
    (versions / f"{rev}.py").write_text(
        f"revision = '{rev}'\ndown_revision = {down_repr}\nbranch_labels = {labels}\n"
        "depends_on = None\n\ndef upgrade():\n    pass\n\ndef downgrade():\n    pass\n"
    )


def _dir(tmp_path):
    versions = tmp_path / "versions"
    versions.mkdir()
    return tmp_path, versions


def test_healthy_two_branch_graph(tmp_path):
    root, v = _dir(tmp_path)
    _rev(v, "d1", label="default")
    _rev(v, "d2", "d1")
    _rev(v, "o1", label="org")
    assert cmh.find_problems(root) == []


def test_two_heads_in_one_branch_is_reported(tmp_path):
    root, v = _dir(tmp_path)
    _rev(v, "d1", label="default")
    _rev(v, "d2a", "d1")
    _rev(v, "d2b", "d1")
    _rev(v, "o1", label="org")
    problems = cmh.find_problems(root)
    assert len(problems) == 1
    assert (
        "'default' has 2 heads" in problems[0]
        and "d2a" in problems[0]
        and "d2b" in problems[0]
    )


def test_merge_revision_resolves_the_split(tmp_path):
    root, v = _dir(tmp_path)
    _rev(v, "d1", label="default")
    _rev(v, "d2a", "d1")
    _rev(v, "d2b", "d1")
    _rev(v, "dm", ("d2a", "d2b"))
    _rev(v, "o1", label="org")
    assert cmh.find_problems(root) == []


def test_unlabelled_extra_root_is_reported(tmp_path):
    root, v = _dir(tmp_path)
    _rev(v, "d1", label="default")
    _rev(v, "o1", label="org")
    _rev(v, "stray")
    problems = cmh.find_problems(root)
    assert any("stray" in p for p in problems)
