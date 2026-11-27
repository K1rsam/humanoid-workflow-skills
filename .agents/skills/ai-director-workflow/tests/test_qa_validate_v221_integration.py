#!/usr/bin/env python3
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import qa_validate


class QaValidateV221IntegrationTests(unittest.TestCase):
    def test_authoritative_gate_failures_are_not_adapted_to_pass(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            state.mkdir()
            (state / "asset_inventory.txt").write_text("人物：@[甲CH] @[乙CH]\n", encoding="utf-8")
            cfg = {"workflow_version": "2.21.1", "runtime_feasibility_required": True}
            with (
                patch("qa_direct_execution_semantics_v2_21_1.evaluate_project", return_value={
                    "status": "FAIL", "hard_failures": [{"code": "INTERNAL_POSITION_SLOT_LEAK", "file": "card.md"}],
                }) as direct,
                patch("qa_single_relation_ratio_v2_20_11.audit", return_value={
                    "status": "FAIL", "hard_failures": [{"code": "SINGLE_RELATION_4_TO_1_GLOBAL_MISMATCH"}],
                }) as ratio,
                patch("release_contract_gate.evaluate_project", return_value={
                    "status": "FAIL", "issues": [{"code": "RUNTIME_RELEASE_ARTIFACT_NOT_LISTED", "target": "manifest"}],
                }) as release,
                patch("runtime_critical_path_gate.evaluate_project", return_value={
                    "status": "FAIL", "issues": [{"code": "RUNTIME_FEASIBILITY_REPORT_STALE"}],
                }) as runtime,
            ):
                errors = qa_validate.run_v221_contract_gates(root, state, cfg, True)
            direct.assert_called_once_with(root)
            ratio.assert_called_once()
            release.assert_called_once_with(root)
            runtime.assert_called_once_with(root, require_stored_report=True)
            joined = "\n".join(errors)
            self.assertIn("INTERNAL_POSITION_SLOT_LEAK", joined)
            self.assertIn("SINGLE_RELATION_4_TO_1_GLOBAL_MISMATCH", joined)
            self.assertIn("RUNTIME_RELEASE_ARTIFACT_NOT_LISTED", joined)
            self.assertIn("RUNTIME_FEASIBILITY_REPORT_STALE", joined)


if __name__ == "__main__":
    unittest.main()
