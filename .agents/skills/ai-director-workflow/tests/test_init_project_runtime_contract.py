#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/init_project.py"


class InitProjectRuntimeContractTests(unittest.TestCase):
    def test_director_manifest_covers_entry_and_all_stages(self):
        lines = (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines()
        checks = {path: h for h, path in (line.split("  ", 1) for line in lines)}
        self.assertEqual(len(lines), len(checks))
        self.assertIn("SKILL.md", checks)
        stages = {p.relative_to(ROOT).as_posix() for p in (ROOT / ".agents/skills").glob("*/SKILL.md")}
        self.assertTrue(stages)
        self.assertLessEqual(stages, checks.keys())
        for name, expected in checks.items():
            with self.subTest(file=name):
                path = (ROOT / name).resolve()
                self.assertTrue(path.is_relative_to(ROOT))
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)

    def test_new_current_project_forces_runtime_feasibility(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = Path(td)
            source = workspace / "micro_scene.txt"
            source.write_text("甲：钥匙在这里。", encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONIOENCODING"] = "utf-8"
            result = subprocess.run(
                [
                    sys.executable, str(SCRIPT), str(source),
                    "--model", "Seedance 2.5",
                    "--aspect-ratio", "9:16",
                    "--project-title", "runtime-init-test",
                ],
                cwd=workspace,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=environment,
            )
            self.assertEqual(0, result.returncode, result.stderr or result.stdout)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["resolved_config"]["runtime_feasibility_required"])
            config = json.loads(
                (workspace / "output/runtime-init-test/state/project_config.json").read_text(encoding="utf-8")
            )
            self.assertTrue(config["runtime_feasibility_required"])
            self.assertEqual("2.27.0", config["workflow_version"])
            self.assertEqual("2.6.1", config["humanoid_release"])
            self.assertEqual("2.39.1", config["director_version"])
            self.assertEqual(12, config["handoff_version"])
            self.assertEqual(6.0, config["dialogue_cps"])
            self.assertEqual([5.2, 6.4], config["dialogue_cps_range"])
            self.assertEqual(7.0, config["dialogue_cps_measured_max"])
            self.assertEqual(4.6, config["dialogue_cps_measured_floor_avg"])
            self.assertEqual(4, config["minimum_segment_seconds"])
            self.assertTrue(config["preserve_source_scene_boundaries"])
            self.assertFalse(config["cross_scene_merge_required"])
            self.assertEqual([52, 68], config["source_body_budget"]["seconds"])
            self.assertFalse(config["dialogue_cps_locked"])
            self.assertEqual("TEXT_ANCHOR", config["layout_workflow"])
            self.assertFalse(config["layout_change_forces_segment"])
            self.assertFalse(config["layout_image_required_per_segment"])
            self.assertEqual("CH", config["layout_reference_suffix"])


if __name__ == "__main__":
    unittest.main()
