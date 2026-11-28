import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from catalog_search import main


class CatalogCliTests(unittest.TestCase):
    def test_bundled_search_ignores_notes_and_excludes_executable_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "src").mkdir()
            (repo / "catalog").mkdir()
            (repo / "src" / "catalog_data.rs").write_text(
                'include_str!("../catalog/one.json"),\ninclude_str!("../catalog/two.json"),\n'
                '// include_str!("../catalog/unlisted.json"),\n',
                encoding="utf-8",
            )
            for name, risks in (("one", ["network"]), ("two", []), ("unlisted", [])):
                (repo / "catalog" / f"{name}.json").write_text(json.dumps({
                    "id": name, "name": "Fixture notes " + name, "kind": "guide",
                    "clients": ["Example"], "risks": risks, "starter": True,
                    "body": "do not export body", "config": "do not export config",
                    "install": "do not export command",
                }), encoding="utf-8")
            (repo / "catalog-custom.json").write_text("must not be read", encoding="utf-8")

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(main(["EXAMPLE notes", "--kind", "guide", "--starters-only",
                                       "--risk", "none", "--limit", "1"], repo=repo), 0)
            data = json.loads(stdout.getvalue())
            self.assertEqual(data["total"], 1)
            self.assertIsNone(data["nextOffset"])
            self.assertEqual(data["results"][0]["id"], "two")
            for forbidden in ("install", "config", "body"):
                self.assertNotIn(forbidden, data["results"][0])

    def test_real_entrypoint_rejects_invalid_paging(self):
        script = Path(__file__).with_name("catalog_search.py")
        proc = subprocess.run([sys.executable, script, "--limit", "101"],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("--limit must be", proc.stderr)


if __name__ == "__main__":
    unittest.main()
