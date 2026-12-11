import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_from_github as updater


class BundleUpdateTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.installed = Path(temp.name) / ".agents" / "skills"
        self.write_bundle(self.installed, "2.0.0")

    def write_bundle(self, root, version):
        for index, name in enumerate(updater.SKILLS):
            path = root / name / "SKILL.md"
            path.parent.mkdir(parents=True)
            field = "humanoid_release" if index else "version"
            path.write_text(f'---\nname: {name}\nmetadata:\n  {field}: "{version}"\n---\n', encoding="utf8")

    def test_current_bundle_works_offline(self):
        with patch.object(updater, "fetch", side_effect=OSError("offline")):
            result = updater.check_update(self.installed)
        self.assertEqual((result["version"], result["status"]), ("2.0.0", "fallback"))

    def test_project_revision_reports_new_release_without_switching_executors(self):
        entry = self.installed / updater.SKILLS[0] / "SKILL.md"
        entry.write_text(entry.read_text(encoding="utf8").replace("metadata:", "metadata:\n  distribution: project"),
                         encoding="utf8")
        with patch.object(updater, "fetch", return_value=b'{"tag_name":"v7.0.0"}') as fetch:
            result = updater.check_update(self.installed)
        self.assertEqual(result["skills_root"], str(self.installed))
        self.assertTrue(result["update_available"])
        fetch.assert_called_once()

    def test_offline_mixed_bundle_requires_a_complete_set(self):
        (self.installed / updater.SKILLS[-1] / "SKILL.md").unlink()
        with patch.object(updater, "fetch", side_effect=OSError("offline")):
            with self.assertRaisesRegex(ValueError, "完整可用"):
                updater.check_update(self.installed)
            cached = self.installed.parent / updater.CACHE_DIR / "v2.0.0"
            self.write_bundle(cached, "2.0.0")
            (cached / updater.RECEIPT).write_text(json.dumps({
                "version": "2.0.0", "commit": "a" * 40, "repository": updater.REPOSITORY,
            }), encoding="utf8")
            self.assertEqual(updater.check_update(self.installed)["skills_root"], str(cached))


if __name__ == "__main__":
    unittest.main()
