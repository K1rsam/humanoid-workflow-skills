#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from release_contract_gate import evaluate_project
from release_contract_gate import _strict
from release_contract_gate import scan_release_text
from release_contract_gate import validate_asset_coverage
from release_contract_gate import validate_domain_status
from release_contract_gate import validate_report_formal_hashes
from runtime_critical_path_gate import evaluate_project as evaluate_runtime_project


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


class ReleaseContractTests(unittest.TestCase):
    def test_project_workflow_version_activates_strict_release_contract(self):
        self.assertTrue(_strict({"workflow_version": "2.21.1-project"}))

    def test_release_path_and_raw_leaks(self):
        text = r'username: example-user; source=C:\Users\example-user\work\cache\card.raw.md'
        codes = {item["code"] for item in scan_release_text(Path("QA报告.json"), text, username="example-user")}
        self.assertIn("RELEASE_ABSOLUTE_WINDOWS_PATH_LEAK", codes)
        self.assertIn("RELEASE_WORK_PATH_LEAK", codes)
        self.assertIn("RELEASE_LOCAL_USERNAME_LEAK", codes)
        self.assertIn("RELEASE_RAW_ARTIFACT_LEAK", codes)

    def test_internal_state_path_is_not_public_release_surface(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_json(root / "state" / "project_config.json", {"machine_continuity_gates_required": False})
            write_json(root / "state" / "checkpoints" / "internal.json", {"source": r"C:\Users\example-user\cache\x.raw.md"})
            (root / "README.md").write_text("clean release", encoding="utf-8")
            result = evaluate_project(root)
            self.assertEqual("PASS", result["status"], result)

    def test_old_state_finalizer_report_leak_is_on_fallback_release_surface(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            write_json(state / "project_config.json", {"machine_continuity_gates_required": False})
            fixture = ROOT / "tests" / "fixtures" / "release_leak_old_finalizer_batch_report.json"
            (state / "finalizer_batch_report.json").write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")
            result = evaluate_project(root)
            codes = {item["code"] for item in result["issues"]}
            self.assertIn("RELEASE_ABSOLUTE_WINDOWS_PATH_LEAK", codes)
            self.assertIn("RELEASE_WORK_PATH_LEAK", codes)
            self.assertIn("RELEASE_RAW_ARTIFACT_LEAK", codes)

    def test_release_manifest_is_authoritative_public_surface(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            write_json(state / "project_config.json", {"machine_continuity_gates_required": False})
            write_json(state / "internal_report.json", {"source": r"C:\Users\example-user\cache\x.raw.md"})
            (root / "README.md").write_text("clean", encoding="utf-8")
            write_json(state / "release_manifest.json", {"files": ["README.md"]})
            result = evaluate_project(root)
            self.assertEqual("PASS", result["status"], result)

    def test_formal_sha_fresh_then_stale(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            formal = root / "07_正式提示词.md"
            formal.write_text("formal-v1", encoding="utf-8")
            digest = hashlib.sha256(formal.read_bytes()).hexdigest()
            report = root / "QA_report.json"
            write_json(report, {"status": "PASS", "formal_sha256": {formal.name: digest}})
            self.assertEqual([], validate_report_formal_hashes(root, [report], strict=True))
            formal.write_text("formal-v2", encoding="utf-8")
            issues = validate_report_formal_hashes(root, [report], strict=True)
            self.assertTrue(any(item["code"] == "RELEASE_FORMAL_SHA_STALE" for item in issues), issues)

    def test_passing_qa_report_requires_formal_sha_in_strict_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = root / "QA报告.json"
            write_json(report, {"status": "PASS"})
            issues = validate_report_formal_hashes(root, [report], strict=True)
            self.assertTrue(any(item["code"] == "RELEASE_QA_FORMAL_SHA_MISSING" for item in issues), issues)

    def test_domain_status_requires_four_scopes(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td)
            write_json(state / "release_contract.json", {
                "text_contract_status": "TEXT_STRUCTURAL_PASS",
                "media_validation_status": "MEDIA_CONTINUITY_UNVERIFIED",
                "release_status": "READY_FOR_GENERATION",
                "continuity_claim": "TEXT_STATE_AND_EDIT_INTERFACE_VALIDATED_MEDIA_UNVERIFIED",
            })
            self.assertEqual([], validate_domain_status(state, strict=True))
            write_json(state / "integrity_report.json", {"status": "PASS"})
            issues = validate_domain_status(state, strict=True)
            self.assertTrue(any(item["code"] == "UNSCOPED_MACHINE_STATUS" for item in issues), issues)

    def test_missing_domain_status_is_legacy_compatible_only(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td)
            write_json(state / "calibration_state.json", {"status": "PASS"})
            self.assertEqual([], validate_domain_status(state, strict=False))
            codes = {item["code"] for item in validate_domain_status(state, strict=True)}
            self.assertIn("DOMAIN_STATUS_FIELDS_MISSING", codes)
            self.assertIn("UNSCOPED_MACHINE_STATUS", codes)

    def test_ambiguous_legacy_domain_values_fail_in_strict_mode(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td)
            write_json(state / "release_contract.json", {
                "text_contract_status": "PASS",
                "media_validation_status": "NOT_RUN",
                "release_status": "READY",
                "continuity_claim": "VERIFIED_BY_MACHINE_STATE",
            })
            codes = {item["code"] for item in validate_domain_status(state, strict=True)}
            self.assertIn("TEXT_CONTRACT_STATUS_NOT_PASS", codes)
            self.assertIn("MEDIA_VALIDATION_STATUS_FAIL", codes)
            self.assertIn("RELEASE_STATUS_NOT_PASS", codes)
            self.assertIn("CONTINUITY_CLAIM_NOT_MACHINE_VERIFIED", codes)

    def test_resolved_asset_coverage_requires_real_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            write_json(state / "coverage_ledger.json", {
                "tag_syntax_coverage": 1.0,
                "resolved_asset_coverage": {"value": 1.0, "basis": "PLATFORM_ASSET_RESOLUTION", "required_count": 1},
                "asset_resolution_records": [{"handle": "甲CH", "platform_asset_id": "asset_123"}],
            })
            self.assertEqual([], validate_asset_coverage(root, state, strict=True))

    def test_tag_coverage_cannot_impersonate_resolved_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            write_json(state / "coverage_ledger.json", {
                "tag_syntax_coverage": 1.0,
                "resolved_asset_coverage": {"value": 1.0, "derived_from": "tag_syntax_coverage", "required_count": 1},
                "asset_resolution_records": [{"handle": "甲CH"}],
            })
            codes = {item["code"] for item in validate_asset_coverage(root, state, strict=True)}
            self.assertIn("ASSET_COVERAGE_DOMAIN_CONFLATION", codes)
            self.assertIn("RESOLVED_ASSET_COVERAGE_WITHOUT_EVIDENCE", codes)

    def test_real_local_asset_file_is_resolution_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            asset = root / "assets" / "character.png"
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b"real-asset")
            write_json(state / "coverage_ledger.json", {
                "tag_syntax_coverage": 1.0,
                "resolved_asset_coverage": {"value": 1.0, "basis": "FILE_RESOLUTION", "required_count": 1},
                "asset_resolution_records": [{"handle": "甲CH", "file_path": "assets/character.png"}],
            })
            self.assertEqual([], validate_asset_coverage(root, state, strict=True))

    def test_complete_strict_release_contract_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            write_json(state / "project_config.json", {"machine_continuity_gates_required": True})
            write_json(state / "release_contract.json", {
                "text_contract_status": "TEXT_STRUCTURAL_PASS",
                "media_validation_status": "MEDIA_CONTINUITY_UNVERIFIED",
                "release_status": "READY_FOR_GENERATION",
                "continuity_claim": "TEXT_STATE_AND_EDIT_INTERFACE_VALIDATED_MEDIA_UNVERIFIED",
            })
            write_json(state / "coverage_ledger.json", {
                "tag_syntax_coverage": 1.0,
                "resolved_asset_coverage": {"value": 1.0, "basis": "PLATFORM_ASSET_RESOLUTION", "required_count": 1},
                "asset_resolution_records": [{"handle": "甲CH", "platform_asset_id": "asset_123"}],
            })
            formal = root / "07_正式提示词.md"
            formal.write_text("clean formal", encoding="utf-8")
            digest = hashlib.sha256(formal.read_bytes()).hexdigest()
            write_json(root / "QA_report.json", {"status": "PASS", "formal_sha256": {formal.name: digest}})
            result = evaluate_project(root)
            self.assertEqual("PASS", result["status"], result)

    def test_v221_release_manifest_must_list_runtime_graph_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            write_json(state / "project_config.json", {
                "workflow_version": "2.21.1",
                "runtime_feasibility_required": True,
            })
            write_json(state / "release_manifest.json", {"files": []})
            result = evaluate_project(root)
            matching = [item for item in result["issues"] if item["code"] == "RUNTIME_RELEASE_ARTIFACT_NOT_LISTED"]
            self.assertEqual(1, len(matching), result)
            self.assertEqual(
                ["state/runtime_feasibility_report.json", "state/temporal_beat_graph.json"],
                matching[0]["targets"],
            )

    def test_v221_release_with_listed_fresh_runtime_artifacts_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state"
            write_json(state / "project_config.json", {
                "workflow_version": "2.21.1",
                "runtime_feasibility_required": True,
                "machine_continuity_gates_required": True,
            })
            write_json(state / "release_contract.json", {
                "text_contract_status": "TEXT_STRUCTURAL_PASS",
                "media_validation_status": "MEDIA_CONTINUITY_UNVERIFIED",
                "release_status": "READY_FOR_GENERATION",
                "continuity_claim": "TEXT_STATE_AND_EDIT_INTERFACE_VALIDATED_MEDIA_UNVERIFIED",
            })
            write_json(state / "coverage_ledger.json", {
                "tag_syntax_coverage": 1.0,
                "resolved_asset_coverage": {
                    "value": 1.0, "basis": "PLATFORM_ASSET_RESOLUTION", "required_count": 1,
                },
                "asset_resolution_records": [{"handle": "甲CH", "platform_asset_id": "asset_123"}],
            })
            formal = root / "episodes/EP001/cards/1-1A.md"
            formal.parent.mkdir(parents=True)
            formal.write_text(
                "抽卡时长：5秒\n【Seedance直接执行区｜整段复制】\n时长：5秒\n镜头1：甲近景。\n",
                encoding="utf-8",
            )
            digest = hashlib.sha256(formal.read_bytes()).hexdigest()
            write_json(state / "temporal_beat_graph.json", {
                "schema_version": "1.0",
                "scope": "release-test",
                "locked_card_ids": ["1-1A"],
                "minimum_necessary_card_count": 1,
                "card_boundary_reasons": [],
                "formal_sha256": {"1-1A": digest},
                "cards": [{
                    "id": "1-1A", "cap_seconds": 30, "selected_seconds": 5,
                    "shots": [{
                        "id": 1, "allocated_seconds": 5,
                        "beats": [{
                            "id": "a", "event_phase_id": "a", "kind": "action",
                            "description": "甲完成抬眼",
                            "seconds": {"floor": 5, "preferred": 5, "ceiling": 5},
                            "evidence": {"kind": "DIRECTOR_ESTIMATE", "basis": "release test"},
                        }],
                    }],
                }],
            })
            runtime = evaluate_runtime_project(root)
            self.assertEqual("PASS", runtime["status"], runtime)
            write_json(state / "runtime_feasibility_report.json", runtime)
            write_json(state / "release_manifest.json", {"files": [
                "episodes/EP001/cards/1-1A.md",
                "state/temporal_beat_graph.json",
                "state/runtime_feasibility_report.json",
            ]})
            result = evaluate_project(root)
            self.assertEqual("PASS", result["status"], result)


if __name__ == "__main__":
    unittest.main()
