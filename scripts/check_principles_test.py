import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_principles as cp

GOOD_EVIDENCE = "- 2026-10-02 · PR #1 · Ein Satz. · discovery"


def render(slug, status, warum="Weil es sonst bricht.", messbar="", pruefbar="", gate="",
           belege=(GOOD_EVIDENCE,)):
    return (
        f"---\nslug: {slug}\nstatus: {status}\n---\n# Titel\n"
        f"**Warum besser:** {warum}\n**Woran messbar:** {messbar}\n"
        f"**Prüfbar durch:** {pruefbar}\n**Gate:** {gate}\n**Belege:**\n"
        + "\n".join(belege) + "\n"
    )


class CheckPrinciplesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.dir = self.root / "principles"
        self.dir.mkdir()
        (self.root / "real_check.py").write_text("", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, slug, **kwargs):
        status = kwargs.pop("status", "observed")
        path = self.dir / f"{slug}.md"
        path.write_text(render(slug, status, **kwargs), encoding="utf-8")
        return cp.parse(path)

    def test_valid_observed_passes(self):
        self.assertEqual(cp.validate(self.write("a"), self.root), [])

    def test_slug_must_match_filename(self):
        p = self.write("a")
        p.slug = "other"
        self.assertTrue(any("slug" in e for e in cp.validate(p, self.root)))

    def test_invalid_status_fails(self):
        errors = cp.validate(self.write("a", status="done"), self.root)
        self.assertTrue(any("status" in e for e in errors))

    def test_measurable_requires_messbar(self):
        errors = cp.validate(self.write("a", status="measurable"), self.root)
        self.assertTrue(any("Woran messbar" in e for e in errors))

    def test_checked_requires_existing_path(self):
        p = self.write("a", status="checked", messbar="x", pruefbar="`gone.py`")
        self.assertTrue(any("Prüfbar durch" in e for e in cp.validate(p, self.root)))
        p = self.write("a", status="checked", messbar="x", pruefbar="`real_check.py`")
        self.assertEqual(cp.validate(p, self.root), [])

    def test_gated_requires_existing_gate_path(self):
        p = self.write("a", status="gated", messbar="x", pruefbar="`real_check.py`", gate="`moved.sh`")
        self.assertTrue(any("Gate" in e for e in cp.validate(p, self.root)))
        p = self.write("a", status="gated", messbar="x", pruefbar="`real_check.py`", gate="`real_check.py`")
        self.assertEqual(cp.validate(p, self.root), [])

    def test_every_referenced_path_must_exist(self):
        p = self.write("a", status="checked", messbar="x", pruefbar="`real_check.py` und `moved/other.js`")
        self.assertTrue(any("Prüfbar durch" in e for e in cp.validate(p, self.root)))

    def test_directory_does_not_count_as_check(self):
        (self.root / "somedir").mkdir()
        p = self.write("a", status="checked", messbar="x", pruefbar="`somedir/`")
        self.assertTrue(any("Prüfbar durch" in e for e in cp.validate(p, self.root)))

    def test_commands_next_to_paths_are_ignored(self):
        p = self.write("a", status="gated", messbar="x", pruefbar="`real_check.py`",
                       gate="`real_check.py` (ruft `npm run lint` auf)")
        self.assertEqual(cp.validate(p, self.root), [])

    def test_evidence_format_enforced(self):
        p = self.write("a", belege=("- 2026-10-02 · PR #1 · Satz ohne Modus",))
        self.assertTrue(any("Beleg" in e for e in cp.validate(p, self.root)))

    def test_requires_at_least_one_evidence(self):
        p = self.write("a", belege=())
        self.assertTrue(any("Belege" in e for e in cp.validate(p, self.root)))

    def test_index_must_list_every_slug(self):
        p = self.write("a")
        readme = self.dir / "README.md"
        readme.write_text("# Index\n", encoding="utf-8")
        self.assertTrue(cp.check_index([p], readme))
        readme.write_text("# Index\n- [a](a.md)\n", encoding="utf-8")
        self.assertEqual(cp.check_index([p], readme), [])

    def test_load_all_skips_readme_and_template(self):
        self.write("a")
        (self.dir / "README.md").write_text("x", encoding="utf-8")
        (self.dir / "template.md").write_text("x", encoding="utf-8")
        self.assertEqual([p.slug for p in cp.load_all(self.dir)], ["a"])

    def test_checklist_excludes_gated(self):
        a = self.write("a", warum="Grund A.")
        g = self.write("g", status="gated", messbar="x", pruefbar="`real_check.py`", gate="`real_check.py`")
        out = cp.checklist([a, g])
        self.assertIn("a (observed): Grund A.", out)
        self.assertNotIn("g (gated)", out)


if __name__ == "__main__":
    unittest.main()
