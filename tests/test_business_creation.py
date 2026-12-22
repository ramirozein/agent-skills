"""Bootstrap a project from a portable copy of the verification skill."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/software-engineering"


class CreationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.project = self.base / "sample project"
        self.project.mkdir()
        self.target = self.project / "business-logic"
        self.skill = self.base / "skill"
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns("__pycache__"))
        self.template = self.skill / "assets/business-logic"

    def create(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-I", "-S", self.skill / "scripts/create.py", self.project, *args],
            capture_output=True, text=True, cwd=self.base, timeout=10,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_new_project_contains_only_runtime_and_unpopulated_specification(self):
        cache = self.template / "verifier/__pycache__"
        cache.mkdir()
        (cache / "old.pyc").write_bytes(b"unused")
        (self.template / "verifier/notes.txt").write_text("unused")
        self.create("--validation", "prolog")
        package = self.target / "verifier"
        modules = list((self.template / "verifier").glob("*.py"))
        self.assertCountEqual(package.iterdir(), [package / source.name for source in modules])
        for source in [self.template / "verify.py", *modules]:
            destination = self.target / source.relative_to(self.template)
            self.assertFalse(destination.is_symlink())
            self.assertEqual(destination.read_bytes(), source.read_bytes())
        for name in ("adapters", "reports", "diagrams"):
            self.assertEqual(list((self.target / name).iterdir()), [])
        for name in ("model.pl", "rules.pl", "scenarios.json"):
            self.assertFalse((self.target / name).exists())
        self.assertEqual((self.target / "specification.md").read_text(), "")

    def test_collect_requirements_before_choosing_a_validation_language(self):
        self.create()
        self.assertEqual({p.name for p in self.target.iterdir()}, {"diagrams", "specification.md"})
        spec = self.target / "specification.md"
        spec.write_text("My project")
        self.create("--validation", "python")
        self.assertEqual(spec.read_text(), "My project")
        self.assertTrue((self.target / "verify.py").is_file())
        self.assertFalse((self.target / "validations.py").exists())
        self.assertFalse((self.target / "verifier").exists())
        self.assertFalse(list(self.target.rglob("*.pl")))
        self.create("--validation", "prolog", status=2)
        self.assertEqual(spec.read_text(), "My project")

    def test_no_bundled_business_program(self):
        self.assertFalse(list(self.skill.rglob("*.pl")))
        self.assertFalse(list(self.skill.rglob("scenarios.json")))
        self.create("--example", status=2)
        self.assertFalse(self.target.exists())

    def test_existing_project_files_are_preserved(self):
        self.create()
        model = self.target / "model.pl"
        model.write_text("custom.")
        self.create(status=2)
        self.assertEqual(model.read_text(), "custom.")

    def test_missing_project_is_not_created(self):
        self.project = self.project / "missing"
        self.create(status=2)
        self.assertFalse(self.project.exists())

    def test_destination_symlink_is_not_followed(self):
        outside = self.base / "outside"
        outside.mkdir()
        self.target.symlink_to(outside, target_is_directory=True)
        self.create(status=2)
        self.assertTrue(self.target.is_symlink())
        self.assertEqual(list(outside.iterdir()), [])

    def test_linked_source_is_rejected_before_writing(self):
        (self.template / "verifier/extra.py").symlink_to(self.template / "verify.py")
        self.create("--validation", "prolog", status=2)
        self.assertFalse(self.target.exists())
